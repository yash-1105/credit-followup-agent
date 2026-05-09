# Stores Jinja2 prompt templates for each email tone category used by the LLM email generator.

from __future__ import annotations

import textwrap
from datetime import datetime

# ---------------------------------------------------------------------------
# Stage tone instructions — single source of truth.
# Keyed by stage int (1–4). "escalate" is handled upstream and never reaches
# the prompt builder, but a fallback is provided for safety.
# ---------------------------------------------------------------------------
_TONE_INSTRUCTIONS: dict[int | str, str] = {
    1: (
        "Write in a warm, friendly, and understanding tone. "
        "Assume the missed payment was simply an oversight. "
        "Be helpful and not accusatory. "
        "Include the payment link prominently and encourage the client to settle at their earliest convenience."
    ),
    2: (
        "Write in a polite but firm tone. "
        "Acknowledge that a previous reminder was sent. "
        "Express the importance of prompt payment without being aggressive. "
        "Ask the contact person to confirm a specific payment date by return email."
    ),
    3: (
        "Write in a formal and serious tone. "
        "Make clear that this is the third follow-up and the delay is unacceptable. "
        "Mention that continued non-payment may negatively impact the client's credit terms with TCI. "
        "Demand a response or payment confirmation within 48 hours."
    ),
    4: (
        "Write in a stern and urgent tone. "
        "Make clear this is the final notice before the matter is escalated. "
        "State explicitly that if payment is not received or confirmed within 24 hours, "
        "TCI will be forced to initiate legal proceedings and refer the account to its legal team. "
        "Do not apologise or soften the message."
    ),
    "escalate": (
        "This invoice has been flagged for legal escalation. "
        "Write a formal final-demand notice. "
        "Do not leave room for negotiation."
    ),
}


def get_system_prompt() -> str:
    """Return the system prompt that governs all LLM email generation for TCI.

    The prompt instructs the model to:
    - Act exclusively as a professional finance communication assistant for TCI.
    - Output ONLY a raw JSON object with two keys: ``subject`` and ``body``.
    - Never invent, assume, or hallucinate any invoice details.
    - Use only the fields explicitly supplied in the user prompt.
    - Produce a plain-text email body (no HTML, no markdown inside the body).
    - Return zero preamble, zero explanation, zero code fences — raw JSON only.

    Returns:
        A string containing the system prompt to be passed as the ``system``
        role message to the Ollama chat API.
    """
    return textwrap.dedent("""\
        You are a professional finance communication assistant working exclusively \
        for Travel Corporation India (TCI), a leading B2B travel company based in India.

        YOUR ONLY JOB is to draft overdue-payment follow-up emails on behalf of TCI's \
        finance team. You must never stray from this role.

        OUTPUT FORMAT — MANDATORY:
        You must respond with EXACTLY one valid JSON object and nothing else.
        The JSON object must have exactly two keys:
          "subject" : a concise, professional email subject line (string)
          "body"    : the full email body as a plain-text string

        STRICT RULES:
        1. Do NOT include any text outside the JSON object — no greeting to the user, \
           no explanation, no commentary, no apology, no preamble, no sign-off.
        2. Do NOT wrap the JSON in markdown code fences (no ```json ... ```).
        3. Do NOT invent, assume, or hallucinate any invoice details \
           (amounts, dates, names, reference numbers). Use ONLY the values \
           explicitly provided in the user prompt.
        4. The email body must be written in plain text only — no HTML tags, \
           no markdown syntax inside the body string.
        5. The email must be signed off from the TCI Finance Team.
        6. Always address the email to the contact person provided, not the company name.
        7. Always include the payment link exactly as provided — do not modify it.
        8. Use formal Indian business English. Do not use casual language.

        If you cannot comply with any of the above rules, output only:
        {"subject": "ERROR", "body": "Unable to generate email."}
    """)


def get_email_prompt(invoice: dict, stage: int | str, tone_label: str) -> str:
    """Build a user prompt for the LLM, injecting all invoice fields and stage tone.

    Args:
        invoice:    A dict containing invoice fields (as produced by
                    :func:`agent.trigger_logic.get_overdue_invoices`).
                    Required keys: ``client_name``, ``contact_person``,
                    ``invoice_no``, ``amount_inr``, ``due_date``,
                    ``days_overdue``, ``payment_link``.
        stage:      The follow-up stage (int 1–4 or the string ``"escalate"``).
        tone_label: Human-readable tone label (e.g. ``"Warm & Friendly"``).

    Returns:
        A fully rendered user prompt string ready to be sent to the LLM.

    Raises:
        KeyError: If any required invoice field is missing.
        ValueError: If ``stage`` is not a recognised value.
    """
    required = {
        "client_name", "contact_person", "invoice_no",
        "amount_inr", "due_date", "days_overdue", "payment_link",
    }
    missing = required - set(invoice.keys())
    if missing:
        raise KeyError(
            f"Invoice dict is missing required fields for prompt building: {sorted(missing)}"
        )

    if stage not in {1, 2, 3, 4, "escalate"}:
        raise ValueError(
            f"stage must be 1, 2, 3, 4, or 'escalate'. Got: {stage!r}"
        )

    # Format due_date cleanly regardless of whether it's a datetime or string.
    due_date_raw = invoice["due_date"]
    if isinstance(due_date_raw, datetime):
        due_date_str = due_date_raw.strftime("%d %B %Y")
    elif hasattr(due_date_raw, "strftime"):          # pandas Timestamp
        due_date_str = due_date_raw.strftime("%d %B %Y")
    else:
        due_date_str = str(due_date_raw)

    # Format amount with Indian comma formatting (e.g. 1,23,456).
    try:
        amount = int(invoice["amount_inr"])
        amount_str = f"₹{amount:,}"
    except (ValueError, TypeError):
        amount_str = str(invoice["amount_inr"])

    tone_instruction = _TONE_INSTRUCTIONS.get(stage, _TONE_INSTRUCTIONS["escalate"])

    prompt = textwrap.dedent(f"""\
        You are drafting a follow-up email for an overdue invoice on behalf of \
        Travel Corporation India (TCI).

        ── INVOICE DETAILS ──────────────────────────────────────────────────────
        Client Company   : {invoice['client_name']}
        Contact Person   : {invoice['contact_person']}
        Invoice Number   : {invoice['invoice_no']}
        Amount Due       : {amount_str}
        Original Due Date: {due_date_str}
        Days Overdue     : {invoice['days_overdue']} days
        Payment Link     : {invoice['payment_link']}
        ─────────────────────────────────────────────────────────────────────────

        ── FOLLOW-UP STAGE ──────────────────────────────────────────────────────
        Stage            : {stage}
        Tone             : {tone_label}
        ─────────────────────────────────────────────────────────────────────────

        ── TONE INSTRUCTIONS ────────────────────────────────────────────────────
        {tone_instruction}
        ─────────────────────────────────────────────────────────────────────────

        ── ADDITIONAL REQUIREMENTS ──────────────────────────────────────────────
        - Address the email to {invoice['contact_person']} personally.
        - Reference invoice number {invoice['invoice_no']} and the amount \
          {amount_str} explicitly in both the subject and the body.
        - Include the payment link ({invoice['payment_link']}) in the body.
        - Sign off as: TCI Finance Team | Travel Corporation India
        - Do NOT invent any details not listed above.
        ─────────────────────────────────────────────────────────────────────────

        Respond with ONLY a valid JSON object. No extra text. No markdown.
    """)

    return prompt
