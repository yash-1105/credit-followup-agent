# Records every generated and dispatched email to a structured audit trail for compliance.

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich import box

# Valid values for the send_status field — enforced at log time.
VALID_SEND_STATUSES = {"sent", "sent_dry_run", "failed", "no_email_sent"}

# Body preview character limit (for the audit log summary field).
_BODY_PREVIEW_LEN = 120

# Directory where full email .txt files are saved.
_EMAILS_DIR = Path("output") / "emails"

_console = Console()


class AuditLogger:
    """Persistent JSON audit log for all follow-up emails and escalations.

    Provides three write methods (:meth:`log_email`, :meth:`log_escalation`,
    :meth:`save`) and one reporting method (:meth:`print_summary`).

    Records accumulate in memory in :attr:`records` and are only flushed to
    disk when :meth:`save` is explicitly called, giving the caller control
    over when I/O happens.

    Example::

        logger = AuditLogger()
        logger.log_email(invoice, stage=1, tone_label="Warm & Friendly",
                         email=result, send_status="sent_dry_run")
        logger.save()
        logger.print_summary()
    """

    def __init__(self, log_path: str | Path = "output/audit_log.json") -> None:
        """Initialise the logger, creating the output directory and loading
        any existing log data.

        Args:
            log_path: Path to the JSON audit log file.
                      Defaults to ``output/audit_log.json``.
        """
        self.log_path = Path(log_path)

        # Ensure the output directory exists.
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        # Load existing records so each run appends rather than overwrites.
        if self.log_path.exists() and self.log_path.stat().st_size > 0:
            try:
                with self.log_path.open("r", encoding="utf-8") as fh:
                    self.records: list[dict] = json.load(fh)
            except (json.JSONDecodeError, OSError):
                # Corrupt or unreadable file — start fresh rather than crash.
                self.records = []
        else:
            self.records = []

    # ──────────────────────────────────────────────────────────────────────────
    # Write methods
    # ──────────────────────────────────────────────────────────────────────────

    def log_email(
        self,
        invoice: dict,
        stage: int | str,
        tone_label: str,
        email: dict,
        send_status: str,
    ) -> None:
        """Append an email-send audit record to :attr:`records`.

        Args:
            invoice:     The invoice dict (must contain ``invoice_no``,
                         ``client_name``, ``client_email``, ``amount_inr``,
                         ``days_overdue``).
            stage:       Follow-up stage int (1–4) or ``"escalate"``.
            tone_label:  Human-readable tone label.
            email:       Result dict from :func:`agent.email_generator.generate_email`.
                         Expected keys: ``subject``, ``body``.
            send_status: One of ``"sent"``, ``"sent_dry_run"``, ``"failed"``.

        Raises:
            ValueError: If ``send_status`` is not a recognised value.

        Note:
            Does **not** write to disk — call :meth:`save` afterwards.
        """
        if send_status not in VALID_SEND_STATUSES:
            raise ValueError(
                f"Invalid send_status {send_status!r}. "
                f"Must be one of: {sorted(VALID_SEND_STATUSES)}"
            )

        body: str = email.get("body", "")
        body_preview = (body[:_BODY_PREVIEW_LEN] + "...") if len(body) > _BODY_PREVIEW_LEN else body
        invoice_no: str = invoice.get("invoice_no", "UNKNOWN")

        record = {
            "timestamp":    datetime.now().isoformat(),
            "invoice_no":   invoice_no,
            "client_name":  invoice.get("client_name", ""),
            "client_email": invoice.get("client_email", ""),
            "amount_inr":   invoice.get("amount_inr", 0),
            "days_overdue": invoice.get("days_overdue", 0),
            "stage":        stage,
            "tone_label":   tone_label,
            "subject":      email.get("subject", ""),
            "body_preview": body_preview,
            "body":         body,
            "send_status":  send_status,
        }

        self.records.append(record)

        # ── Write full email to a standalone .txt file ─────────────────────
        self._save_email_file(invoice_no, email.get("subject", ""), body, send_status)

    def log_escalation(self, invoice: dict) -> None:
        """Append an escalation audit record (no email sent).

        Args:
            invoice: The invoice dict (must contain ``invoice_no``,
                     ``client_name``, ``days_overdue``).

        Note:
            Does **not** write to disk — call :meth:`save` afterwards.
        """
        record = {
            "timestamp":    datetime.now().isoformat(),
            "invoice_no":   invoice.get("invoice_no", ""),
            "client_name":  invoice.get("client_name", ""),
            "days_overdue": invoice.get("days_overdue", 0),
            "action":       "flagged_for_legal_review",
            "send_status":  "no_email_sent",
        }

        self.records.append(record)

    def _save_email_file(
        self,
        invoice_no: str,
        subject: str,
        body: str,
        send_status: str,
    ) -> None:
        """Write the full email body to output/emails/{invoice_no}.txt."""
        _EMAILS_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = invoice_no.replace("/", "-").replace("\\", "-")
        file_path = _EMAILS_DIR / f"{safe_name}.txt"
        with file_path.open("w", encoding="utf-8") as fh:
            fh.write(f"Invoice  : {invoice_no}\n")
            fh.write(f"Status   : {send_status}\n")
            fh.write(f"Subject  : {subject}\n")
            fh.write("-" * 72 + "\n\n")
            fh.write(body)
            fh.write("\n")

    def save(self) -> None:
        """Flush :attr:`records` to disk as pretty-printed JSON.

        Creates or overwrites :attr:`log_path` atomically using a write-then-
        rename pattern to avoid partial writes on crash.
        """
        tmp_path = self.log_path.with_suffix(".tmp")
        try:
            with tmp_path.open("w", encoding="utf-8") as fh:
                json.dump(self.records, fh, indent=2, ensure_ascii=False, default=str)
            tmp_path.replace(self.log_path)
        finally:
            # Clean up temp file if the rename failed.
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    # ──────────────────────────────────────────────────────────────────────────
    # Reporting
    # ──────────────────────────────────────────────────────────────────────────

    def print_summary(self) -> None:
        """Print a colour-coded Rich table summarising all audit records.

        Colour scheme:
        - **Green**  — ``sent_dry_run`` (email previewed in dry-run mode)
        - **Cyan**   — ``sent`` (email actually dispatched)
        - **Red**    — ``flagged_for_legal_review`` / ``no_email_sent``
        - **Yellow** — ``failed`` (generation or send error)
        """
        table = Table(
            title="[bold white]TCI Credit Follow-Up — Audit Summary[/bold white]",
            box=box.ROUNDED,
            show_lines=True,
            header_style="bold cyan",
            title_style="bold white on dark_blue",
            padding=(0, 1),
        )

        table.add_column("Invoice No",    style="bold",   no_wrap=True)
        table.add_column("Client",        style="white",  no_wrap=False, max_width=28)
        table.add_column("Days Overdue",  style="white",  justify="right", no_wrap=True)
        table.add_column("Stage",         style="white",  justify="center", no_wrap=True)
        table.add_column("Status",        style="white",  no_wrap=True)

        if not self.records:
            _console.print("[yellow]No audit records to display.[/yellow]")
            return

        _STATUS_STYLES = {
            "sent_dry_run":           ("✉  sent_dry_run",           "green"),
            "sent":                   ("✔  sent",                    "cyan"),
            "failed":                 ("✘  failed",                  "yellow"),
            "no_email_sent":          ("⚠  no_email_sent",          "red"),
            "flagged_for_legal_review": ("🔴 flagged_for_legal",    "red"),
        }

        for rec in self.records:
            send_status: str = rec.get("send_status", "unknown")
            action: str      = rec.get("action", "")

            # Escalation records use "action" to carry their status label.
            display_key = action if action == "flagged_for_legal_review" else send_status
            label, row_style = _STATUS_STYLES.get(
                display_key,
                (display_key, "white"),
            )

            stage_val = str(rec.get("stage", rec.get("action", "—")))

            table.add_row(
                rec.get("invoice_no",   "—"),
                rec.get("client_name",  "—"),
                str(rec.get("days_overdue", "—")),
                stage_val,
                f"[{row_style}]{label}[/{row_style}]",
            )

        _console.print()
        _console.print(table)
        _console.print(
            f"[dim]Log file → {self.log_path.resolve()}[/dim]\n"
        )
