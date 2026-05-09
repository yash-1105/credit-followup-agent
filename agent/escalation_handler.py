# Handles severely overdue accounts by triggering escalation alerts or legal notice drafts.

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

_console = Console()


def handle_escalation(invoice: dict, logger) -> None:
    """Flag a severely overdue invoice for manual legal review.

    Logs the escalation via the audit logger and prints a prominent Rich
    warning panel to the terminal. No automated email is sent for escalated
    invoices — they are routed to the Finance Manager for manual action.

    Args:
        invoice: Invoice dict as returned by
                 :func:`agent.trigger_logic.get_overdue_invoices`.
                 Must contain: ``invoice_no``, ``client_name``,
                 ``days_overdue``.
        logger:  An :class:`agent.audit_logger.AuditLogger` instance.
                 Its :meth:`log_escalation` method will be called.
    """
    # ── 1. Persist to audit log ────────────────────────────────────────────
    logger.log_escalation(invoice)

    # ── 2. Build panel content ─────────────────────────────────────────────
    invoice_no   = invoice.get("invoice_no",   "UNKNOWN")
    client_name  = invoice.get("client_name",  "UNKNOWN")
    days_overdue = invoice.get("days_overdue", "?")

    content = Text(justify="left")
    content.append("⚠️  ESCALATION FLAGGED\n", style="bold red")
    content.append("\n")
    content.append("Invoice : ", style="bold white")
    content.append(f"{invoice_no}", style="bold yellow")
    content.append("  |  Client : ", style="bold white")
    content.append(f"{client_name}\n", style="bold yellow")
    content.append("Days Overdue : ", style="bold white")
    content.append(f"{days_overdue} days", style="bold red")
    content.append("  |  Action : ", style="bold white")
    content.append("Assigned to Finance Manager\n", style="bold magenta")
    content.append("\n")
    content.append(
        "No automated email will be sent for this record.",
        style="dim white",
    )

    panel = Panel(
        content,
        border_style="bold red",
        title="[bold red]LEGAL ESCALATION[/bold red]",
        title_align="left",
        padding=(1, 2),
    )

    _console.print(panel)
