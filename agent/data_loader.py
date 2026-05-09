# Loads and validates invoice data from CSV/Excel files into structured Pydantic models.

import pandas as pd
from pathlib import Path

# Expected columns — used for validation after loading.
REQUIRED_COLUMNS = {
    "invoice_no",
    "client_name",
    "client_email",
    "amount_inr",
    "due_date",
    "followup_count",
    "days_overdue",
    "contact_person",
    "payment_link",
}

# Default path relative to the project root.
DEFAULT_CSV_PATH = Path(__file__).parent.parent / "data" / "invoices.csv"


def load_invoices(path: str | Path = DEFAULT_CSV_PATH) -> pd.DataFrame:
    """Load and clean the invoices CSV file.

    Args:
        path: Path to the CSV file. Defaults to data/invoices.csv.

    Returns:
        A clean pandas DataFrame with:
        - All required columns present.
        - ``due_date`` parsed as datetime64.
        - Leading/trailing whitespace stripped from string columns.
        - No duplicate invoice numbers.

    Raises:
        FileNotFoundError: If the CSV file does not exist at ``path``.
        ValueError: If required columns are missing or the file is empty.
    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Invoice CSV not found at '{path}'. "
            "Ensure data/invoices.csv exists before running the agent."
        )

    df = pd.read_csv(path)

    # ── Validate required columns ──────────────────────────────────────────────
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"Invoice CSV is missing required columns: {sorted(missing)}"
        )

    if df.empty:
        raise ValueError("Invoice CSV loaded successfully but contains no rows.")

    # ── Parse due_date as datetime ─────────────────────────────────────────────
    df["due_date"] = pd.to_datetime(df["due_date"], format="%Y-%m-%d", errors="coerce")

    # Warn about any rows where due_date failed to parse.
    bad_dates = df[df["due_date"].isna()]
    if not bad_dates.empty:
        raise ValueError(
            f"{len(bad_dates)} row(s) have an unparseable due_date: "
            f"{bad_dates['invoice_no'].tolist()}"
        )

    # ── Strip whitespace from string columns ───────────────────────────────────
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(lambda col: col.str.strip())

    # ── Drop exact duplicate invoice numbers (keep first) ──────────────────────
    duplicates = df[df.duplicated(subset="invoice_no", keep=False)]
    if not duplicates.empty:
        df = df.drop_duplicates(subset="invoice_no", keep="first")

    # ── Enforce sensible types ─────────────────────────────────────────────────
    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    df["days_overdue"] = pd.to_numeric(df["days_overdue"], errors="coerce").astype(int)
    df["followup_count"] = pd.to_numeric(df["followup_count"], errors="coerce").astype(int)

    df = df.reset_index(drop=True)
    return df
