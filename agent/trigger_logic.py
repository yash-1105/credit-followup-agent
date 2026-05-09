# Decides which invoices should trigger a follow-up email based on configurable overdue rules.

from __future__ import annotations

import pandas as pd

# ---------------------------------------------------------------------------
# Stage configuration — single source of truth for all thresholds.
# Each entry: (max_days_inclusive, stage_id, tone_label, action)
# Evaluated in order; first match wins.
# ---------------------------------------------------------------------------
_STAGE_CONFIG: list[tuple[int, int | str, str, str]] = [
    (7,  1,         "Warm & Friendly",    "send_email"),
    (14, 2,         "Polite but Firm",    "send_email"),
    (21, 3,         "Formal & Serious",   "send_email"),
    (30, 4,         "Stern & Urgent",     "send_email"),
]
_ESCALATION: dict = {
    "stage":      "escalate",
    "tone_label": "Legal Escalation",
    "action":     "flag_for_review",
}


def classify_stage(days_overdue: int) -> dict:
    """Map a number of overdue days to a follow-up stage descriptor.

    Args:
        days_overdue: How many calendar days past the due date the invoice is.

    Returns:
        A dict with three keys:
        - ``stage``      – int (1–4) or the string ``"escalate"``.
        - ``tone_label`` – Human-readable tone category for the LLM prompt.
        - ``action``     – ``"send_email"`` or ``"flag_for_review"``.

    Examples:
        >>> classify_stage(3)
        {'stage': 1, 'tone_label': 'Warm & Friendly', 'action': 'send_email'}
        >>> classify_stage(35)
        {'stage': 'escalate', 'tone_label': 'Legal Escalation', 'action': 'flag_for_review'}
    """
    if not isinstance(days_overdue, int) or days_overdue < 0:
        raise ValueError(
            f"days_overdue must be a non-negative integer, got: {days_overdue!r}"
        )

    for max_days, stage, tone_label, action in _STAGE_CONFIG:
        if days_overdue <= max_days:
            return {"stage": stage, "tone_label": tone_label, "action": action}

    # Anything beyond 30 days goes to escalation.
    return dict(_ESCALATION)


def get_overdue_invoices(df: pd.DataFrame) -> list[dict]:
    """Filter invoices that are at least 1 day overdue and enrich with stage info.

    Args:
        df: A clean DataFrame as returned by :func:`agent.data_loader.load_invoices`.

    Returns:
        A list of dicts — one per overdue invoice — each containing all original
        CSV fields plus the three stage keys added by :func:`classify_stage`:
        ``stage``, ``tone_label``, and ``action``.

    Notes:
        Invoices with ``days_overdue == 0`` (due today) are excluded intentionally;
        the agent only chases invoices that are already past their due date.
    """
    overdue_df = df[df["days_overdue"] >= 1].copy()

    records: list[dict] = overdue_df.to_dict("records")

    # Attach stage classification to every record.
    for record in records:
        stage_info = classify_stage(int(record["days_overdue"]))
        record.update(stage_info)

    return records
