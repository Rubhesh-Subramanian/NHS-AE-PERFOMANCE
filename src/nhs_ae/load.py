"""Load the monthly provider-level A&E CSVs published by NHS England.

Column names have changed slightly between releases, so columns are found by pattern
rather than exact name. If a column cannot be found, the error lists what the file contains.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def _norm(col: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", col.lower()).strip()


# name -> (must contain all of these words, must contain none of these)
PATTERNS: dict[str, tuple[list[str], list[str]]] = {
    "org_code": (["org", "code"], ["parent"]),
    "org_name": (["org", "name"], ["parent"]),
    "attendances_t1": (["attendances", "type 1"], ["over", "4hr", "booked", "admission"]),
    "over_4h_t1": (["over", "4", "type 1"], ["decision", "admit", "booked"]),
}


def find_columns(columns: list[str]) -> dict[str, str]:
    found = {}
    normed = {c: _norm(c) for c in columns}
    for key, (need, avoid) in PATTERNS.items():
        matches = [c for c, n in normed.items()
                   if all(w in n for w in need) and not any(w in n for w in avoid)]
        if not matches:
            raise KeyError(f"Could not find a column for '{key}'. Columns in file: {columns}")
        found[key] = min(matches, key=len)  # shortest match is the plainest name
    return found


def parse_period(text: str) -> pd.Timestamp | None:
    """Find 'June 2026', 'JUNE-2026', 'Jun-26' or '2026-06' in a Period cell or a file name."""
    t = text.lower()
    m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s_-]*(\d{4}|\d{2})\b", t)
    if m:
        year = int(m.group(2))
        return pd.Timestamp(year=year + 2000 if year < 100 else year, month=MONTHS[m.group(1)], day=1)
    m = re.search(r"(20\d{2})[-_](\d{2})", t)
    if m:
        return pd.Timestamp(year=int(m.group(1)), month=int(m.group(2)), day=1)
    return None


def load_month(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, thousands=",")
    cols = find_columns(list(raw.columns))
    period = None
    period_col = next((c for c in raw.columns if _norm(c) == "period"), None)
    if period_col is not None and raw[period_col].notna().any():
        period = parse_period(str(raw[period_col].dropna().iloc[0]))
    period = period or parse_period(path.stem)
    if period is None:
        raise ValueError(f"Could not work out the month for {path.name}")

    df = pd.DataFrame({
        "month": period,
        "org_code": raw[cols["org_code"]].astype(str).str.strip(),
        "org_name": raw[cols["org_name"]].astype(str).str.strip(),
        "attendances": pd.to_numeric(raw[cols["attendances_t1"]], errors="coerce"),
        "over_4h": pd.to_numeric(raw[cols["over_4h_t1"]], errors="coerce"),
    })
    # Keep providers with a Type 1 (major, consultant-led) emergency department; drop the national total row
    df = df[(df["attendances"] > 0) & ~df["org_code"].str.upper().isin(["TOTAL", "NAN", "-"])]
    return df.dropna(subset=["attendances", "over_4h"])


def load_folder(folder: Path) -> pd.DataFrame:
    files = sorted(folder.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No CSV files in {folder}")
    df = pd.concat([load_month(f) for f in files], ignore_index=True)
    # Revised files can repeat a month; keep the last loaded (files sort by name)
    return df.drop_duplicates(["month", "org_code"], keep="last").sort_values(["month", "org_code"])
