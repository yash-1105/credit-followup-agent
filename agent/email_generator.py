# Uses the Ollama LLM with Jinja2 prompt templates to generate personalised follow-up emails.

from __future__ import annotations

import json
import os
import re

import ollama
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from prompts.email_prompts import get_email_prompt, get_system_prompt

# ---------------------------------------------------------------------------
# Load environment variables from .env (falls back to .env.example values
# if .env doesn't exist yet — dotenv silently ignores a missing file).
# ---------------------------------------------------------------------------
load_dotenv()

_MODEL: str = os.getenv("OLLAMA_MODEL", "mistral")
_HOST: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Regex that strips ```json ... ``` or ``` ... ``` fences the model may emit
# despite being told not to. Non-greedy, handles optional language tag.
_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)

# Escape table for control chars that are illegal *inside* JSON string values.
# Only used by _sanitize_control_chars — never applied to structural whitespace.
_CTRL_ESCAPE: dict[str, str] = {
    "\x00": "",          # NULL — drop entirely
    "\x08": "\\b",
    "\x09": "\\t",
    "\x0a": "\\n",
    "\x0c": "\\f",
    "\x0d": "\\r",
    **{chr(i): f"\\u{i:04x}" for i in range(0x01, 0x20)
       if chr(i) not in ("\x08", "\x09", "\x0a", "\x0c", "\x0d")},
}


# ---------------------------------------------------------------------------
# Pydantic output model
# ---------------------------------------------------------------------------

class EmailOutput(BaseModel):
    """Validated structure of a single LLM-generated follow-up email."""

    subject: str
    """Concise, professional email subject line."""

    body: str
    """Full plain-text email body addressed to the client contact person."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strip_code_fences(text: str) -> str:
    """Remove any markdown code fences the model may have wrapped around its JSON.

    Tries regex extraction first; falls back to returning the original string
    so that the JSON parser can still attempt to parse it and produce a clear
    error if it fails.
    """
    match = _CODE_FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


def _sanitize_control_chars(text: str) -> str:
    """Escape raw control characters found *inside* JSON string values only.

    Mistral occasionally embeds literal control characters (e.g. a raw newline
    0x0A) inside a JSON string value instead of the proper escape sequence
    ``\\n``.  ``json.loads()`` correctly rejects these as invalid JSON.

    This function walks the text character-by-character, tracking whether the
    cursor is inside a JSON string.  Control characters are only replaced when
    inside a string, so structural whitespace between JSON tokens is preserved.
    """
    result: list[str] = []
    in_string: bool = False
    escape_next: bool = False

    for ch in text:
        if escape_next:
            # The previous char was a backslash — this char is part of an
            # already-valid escape sequence; pass it through unchanged.
            result.append(ch)
            escape_next = False
        elif ch == "\\" and in_string:
            result.append(ch)
            escape_next = True
        elif ch == '"':
            in_string = not in_string
            result.append(ch)
        elif in_string and ch in _CTRL_ESCAPE:
            result.append(_CTRL_ESCAPE[ch])
        else:
            result.append(ch)

    return "".join(result)


def _build_client() -> ollama.Client:
    """Instantiate an Ollama client pointed at the configured host."""
    return ollama.Client(host=_HOST)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_email(invoice: dict, stage: int | str, tone_label: str) -> dict:
    """Generate a personalised follow-up email for a single overdue invoice.

    Uses the local Ollama LLM (model configured via ``OLLAMA_MODEL`` env var)
    to produce a JSON object containing a subject line and email body, then
    validates it with the :class:`EmailOutput` Pydantic model before returning.

    Args:
        invoice:    Invoice dict as returned by
                    :func:`agent.trigger_logic.get_overdue_invoices`.
                    Must include: ``invoice_no``, ``client_name``,
                    ``contact_person``, ``amount_inr``, ``due_date``,
                    ``days_overdue``, ``payment_link``, ``client_email``.
        stage:      Follow-up stage — int 1–4 or the string ``"escalate"``.
        tone_label: Human-readable tone label (e.g. ``"Warm & Friendly"``).

    Returns:
        On success — a dict with keys::

            {
                "subject":      str,   # email subject line
                "body":         str,   # plain-text email body
                "invoice_no":   str,
                "stage":        int | str,
                "tone_label":   str,
                "client_email": str,
            }

        On failure — a dict with keys::

            {
                "error":        str,   # exception message
                "invoice_no":   str,
                "client_email": str,
            }
    """
    invoice_no: str = invoice.get("invoice_no", "UNKNOWN")
    client_email: str = invoice.get("client_email", "UNKNOWN")

    try:
        # ── 1. Build prompts ───────────────────────────────────────────────
        system_prompt: str = get_system_prompt()
        user_prompt: str = get_email_prompt(invoice, stage, tone_label)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ]

        # ── 2. Call Ollama ─────────────────────────────────────────────────
        client = _build_client()
        response = client.chat(model=_MODEL, messages=messages)

        # ── 3. Extract raw text ────────────────────────────────────────────
        raw_content: str = response["message"]["content"]

        # ── 4. Strip any accidental code fences ─────────────────────
        cleaned: str = _strip_code_fences(raw_content)

        # ── 4b. Sanitise raw control characters before parsing ─────────────
        cleaned = _sanitize_control_chars(cleaned)

        # ── 5. Parse JSON ──────────────────────────────────────────────────
        parsed: dict = json.loads(cleaned)

        # ── 6. Validate with Pydantic ──────────────────────────────────────
        output = EmailOutput(**parsed)

        # ── 7. Return enriched result dict ────────────────────────────────
        return {
            "subject":      output.subject,
            "body":         output.body,
            "invoice_no":   invoice_no,
            "stage":        stage,
            "tone_label":   tone_label,
            "client_email": client_email,
        }

    except ValidationError as exc:
        # Pydantic found the JSON but it was missing subject/body keys.
        return {
            "error":        f"LLM response failed schema validation: {exc}",
            "invoice_no":   invoice_no,
            "client_email": client_email,
        }
    except json.JSONDecodeError as exc:
        # Model returned something that isn't valid JSON.
        return {
            "error":        f"LLM returned non-JSON output: {exc}",
            "invoice_no":   invoice_no,
            "client_email": client_email,
        }
    except Exception as exc:  # noqa: BLE001
        # Connection errors, model-not-found, unexpected shapes, etc.
        return {
            "error":        str(exc),
            "invoice_no":   invoice_no,
            "client_email": client_email,
        }
