"""Reading an uploaded CSV and working out which of the four hospital files it is."""

import csv
import io
from collections.abc import Iterator
from dataclasses import dataclass

from .parsing import RowError

# Columns each file must have, in the order the files must be loaded:
# claims need their hospital; payments and activities attach to claims.
COLUMNS: dict[str, tuple[str, ...]] = {
    "accounts": ("account_id", "hospital_name", "city", "state"),
    "claims": (
        "account_id", "claim_number", "patient_ref", "payer_name", "date_of_service",
        "billed_amount", "expected_amount", "denial_date", "denial_received_date",
        "denial_reason", "status", "next_follow_up", "created_at",
    ),
    "payments": ("account_id", "claim_number", "payment_date", "amount", "reference"),
    "activities": ("account_id", "claim_number", "activity_date", "type", "author", "note"),
}
KIND_ORDER = list(COLUMNS)

FRIENDLY_NAMES = {
    "accounts": "hospitals (accounts.csv)",
    "claims": "claims (claims.csv)",
    "payments": "payments (payments.csv)",
    "activities": "activities (activities.csv)",
}


@dataclass
class ParsedFile:
    kind: str
    headers: list[str]
    rows: list[tuple[int, dict[str, str]]]  # (spreadsheet row number, values by column)
    extra_columns: list[str]
    decoded_as_utf8: bool


def decode(content: bytes) -> tuple[str, bool]:
    """UTF-8 (with or without Excel's BOM). Falls back to Windows-1252, which Excel uses on Windows."""
    try:
        return content.decode("utf-8-sig"), True
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace"), False


def normalize_header(name: str) -> str:
    return "_".join(name.strip().lower().split())


def detect_kind(headers: list[str]) -> str:
    present = set(headers)
    matches = [kind for kind, columns in COLUMNS.items() if present.issuperset(columns)]
    if len(matches) == 1:
        return matches[0]
    # Name the closest file type and what it's missing, so the analyst knows what to fix.
    closest = max(COLUMNS, key=lambda kind: len(present & set(COLUMNS[kind])))
    missing = [c for c in COLUMNS[closest] if c not in present]
    if missing and len(present & set(COLUMNS[closest])) >= 2:
        raise RowError(f"This looks like a {FRIENDLY_NAMES[closest]} file but is missing: {', '.join(missing)}")
    raise RowError(
        "Couldn't tell what kind of file this is. Upload the hospitals, claims, payments or activities CSV "
        "with its original column headers."
    )


def parse_csv(content: bytes) -> ParsedFile:
    text, utf8 = decode(content)
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        raw_headers = next(reader)
    except StopIteration:
        raise RowError("The file is empty") from None
    headers = [normalize_header(h) for h in raw_headers]
    kind = detect_kind(headers)
    return ParsedFile(
        kind=kind,
        headers=headers,
        rows=list(_rows(reader, headers)),
        extra_columns=[h for h in headers if h and h not in COLUMNS[kind]],
        decoded_as_utf8=utf8,
    )


def _rows(reader: Iterator[list[str]], headers: list[str]) -> Iterator[tuple[int, dict[str, str]]]:
    for row_number, values in enumerate(reader, start=2):
        if not any(v.strip() for v in values):
            continue  # blank line
        if len(values) != len(headers):
            # Keep the row so the importer can report it instead of silently misaligning columns.
            yield row_number, {"__error__": f"has {len(values)} values but the header has {len(headers)} columns"}
            continue
        yield row_number, dict(zip(headers, values, strict=True))
