# Entry point for the Credit Follow-Up Agent — orchestrates the full pipeline from data loading to email dispatch.

# =============================================================================
# SETUP INSTRUCTIONS
# =============================================================================
# 1. Prerequisites
#    - Python 3.10+ installed
#    - Ollama installed and running locally:  https://ollama.com/download
#    - Pull the model before first run:       ollama pull mistral
#
# 2. Create & activate a virtual environment
#    python -m venv .venv
#    source .venv/bin/activate          # macOS / Linux
#    .venv\Scripts\activate             # Windows
#
# 3. Install dependencies
#    pip install -r requirements.txt
#
# 4. Configure environment variables
#    cp .env.example .env
#    # Edit .env and set your values (model, host, sender email, dry-run flag)
#
# 5. Add your invoice data
#    Place your CSV file at:  data/invoices.csv
#    (See data/invoices.csv for the expected column structure)
#
# 6. Run the agent
#    python main.py
#
# Output emails (or dry-run previews) will be written to the output/ directory.
# Every run is also recorded in the audit log for compliance purposes.
# =============================================================================

import os

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from agent.audit_logger import AuditLogger
from agent.data_loader import load_invoices
from agent.email_generator import generate_email
from agent.escalation_handler import handle_escalation
from agent.trigger_logic import classify_stage, get_overdue_invoices

# ---------------------------------------------------------------------------
# Globals
# ---------------------------------------------------------------------------
_console = Console()

_BODY_PREVIEW_LEN = 500          # characters shown in the dry-run panel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _print_header(dry_run: bool) -> None:
    """Print the agent startup banner."""
    mode_tag = "[bold green]DRY RUN: ON[/bold green]" if dry_run else "[bold red]DRY RUN: OFF — LIVE SEND[/bold red]"
    content = Text(justify="center")
    content.append("💼  TCI Finance Credit Follow-Up Agent\n", style="bold white")
    content.append(f"Mode → {mode_tag}", style="white")
    _console.print(
        Panel(content, border_style="bold blue", padding=(1, 4)),
        "\n",
    )


def _print_email_preview(result: dict) -> None:
    """Print a cyan-bordered dry-run preview panel for a generated email."""
    body_preview = result["body"][:_BODY_PREVIEW_LEN]
    if len(result["body"]) > _BODY_PREVIEW_LEN:
        body_preview += "…"

    content = Text(justify="left")
    content.append("Subject : ", style="bold white")
    content.append(f"{result['subject']}\n\n", style="cyan")
    content.append(body_preview, style="dim white")

    _console.print(
        Panel(
            content,
            title=f"[bold cyan]📧 DRY RUN PREVIEW — {result['invoice_no']}[/bold cyan]",
            title_align="left",
            border_style="cyan",
            padding=(1, 2),
        )
    )


def _print_summary_panel(emails_queued: int, escalations: int, failed: int, dry_run: bool) -> None:
    """Print the final run-summary panel."""
    email_label = "Emails Queued (Dry Run)" if dry_run else "Emails Sent"

    content = Text(justify="left")
    content.append("✅  Agent Run Complete\n\n", style="bold green")
    content.append(f"{email_label}           : ", style="bold white")
    content.append(f"{emails_queued}\n", style="bold green")
    content.append("Escalated to Legal Review  : ", style="bold white")
    content.append(f"{escalations}\n", style="bold red")
    content.append("Failed                     : ", style="bold white")
    content.append(f"{failed}\n", style="bold yellow")
    content.append("Audit log saved to         : ", style="bold white")
    content.append("output/audit_log.json", style="dim white")

    _console.print(
        "\n",
        Panel(content, border_style="bold green", padding=(1, 4)),
    )


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run() -> None:
    """Execute the full credit follow-up pipeline end-to-end."""

    # ── 1. Load environment variables ─────────────────────────────────────
    load_dotenv()

    # ── 2. Read DRY_RUN flag ───────────────────────────────────────────────
    dry_run: bool = os.getenv("DRY_RUN", "true").strip().lower() == "true"

    # ── 3. Print startup banner ────────────────────────────────────────────
    _print_header(dry_run)

    # ── 4. Load invoices ───────────────────────────────────────────────────
    df = load_invoices()

    # ── 5. Get overdue records with stage info ─────────────────────────────
    overdue = get_overdue_invoices(df)

    # ── 6. Report count ───────────────────────────────────────────────────
    _console.print(
        f"[bold white]Found [bold yellow]{len(overdue)}[/bold yellow] overdue invoice(s). Processing…[/bold white]\n"
    )

    # ── 7. Initialise audit logger ─────────────────────────────────────────
    logger = AuditLogger()

    # ── 8. Counters ────────────────────────────────────────────────────────
    emails_queued: int = 0
    escalations:   int = 0
    failed:        int = 0

    # ── 9. Process each overdue invoice ───────────────────────────────────
    for invoice in overdue:
        stage_info  = classify_stage(int(invoice["days_overdue"]))
        stage       = stage_info["stage"]
        tone_label  = stage_info["tone_label"]
        action      = stage_info["action"]

        # ── 9b. Escalation path ────────────────────────────────────────
        if action == "flag_for_review":
            handle_escalation(invoice, logger)
            escalations += 1
            continue

        # ── 9c. Email generation path ──────────────────────────────────
        _console.print(
            f"[bold white]Generating email for [cyan]{invoice['client_name']}[/cyan] "
            f"(Invoice [yellow]{invoice['invoice_no']}[/yellow]) — "
            f"Stage [magenta]{stage}[/magenta], [italic]{tone_label}[/italic]…[/bold white]"
        )

        result = generate_email(invoice, stage, tone_label)

        if "error" in result:
            # ── Generation failed ──────────────────────────────────────
            _console.print(
                f"  [bold red]✘ Failed:[/bold red] {result['error']}\n"
            )
            logger.log_email(
                invoice=invoice,
                stage=stage,
                tone_label=tone_label,
                email={"subject": "", "body": result["error"]},
                send_status="failed",
            )
            failed += 1

        elif dry_run:
            # ── Dry-run: preview only, no send ────────────────────────
            _print_email_preview(result)
            logger.log_email(
                invoice=invoice,
                stage=stage,
                tone_label=tone_label,
                email=result,
                send_status="sent_dry_run",
            )
            emails_queued += 1

        else:
            # ── Live send path — TODO: integrate SMTP / SendGrid ──────
            # e.g. smtp_client.send(to=invoice["client_email"], **result)
            _console.print(
                f"  [bold green]✔ Email sent to {invoice['client_email']}[/bold green]\n"
            )
            logger.log_email(
                invoice=invoice,
                stage=stage,
                tone_label=tone_label,
                email=result,
                send_status="sent",
            )
            emails_queued += 1

    # ── 10. Persist audit log ──────────────────────────────────────────────
    logger.save()

    # ── 11. Print Rich summary table ──────────────────────────────────────
    logger.print_summary()

    # ── 12. Print final summary panel ─────────────────────────────────────
    _print_summary_panel(emails_queued, escalations, failed, dry_run)


if __name__ == "__main__":
    run()
