"""Turning messy cell values into clean ones. Pure functions: no database, easy to test.

Each parser raises RowError with a message an analyst can act on. Messages name the
column, and only echo dates, amounts and identifiers, never patient references or note text.
"""

import hashlib
import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from ..clock import central_to_utc


class RowError(Exception):
    """This row can't be imported. The message is shown to the analyst."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def clean(value: str | None) -> str:
    return (value or "").strip()


def collapse_spaces(value: str | None) -> str:
    return " ".join((value or "").split())


def required(row: dict, column: str) -> str:
    value = clean(row.get(column))
    if not value:
        raise RowError(f"{column} is blank")
    return value


def normalize_claim_number(value: str | None) -> str:
    """'  001895285', '0001895285' and '1895285' are one claim; so are '437517a' and '437517A'."""
    number = clean(value).upper()
    if not number:
        raise RowError("claim_number is blank")
    return number.lstrip("0") or "0"


def normalize_reference(value: str | None) -> str | None:
    """' pmt-243161' and 'PMT-243161' are the same payment."""
    return collapse_spaces(value).upper() or None


def payer_match_key(name: str) -> str:
    return collapse_spaces(name).casefold()


_ISO_DATE = re.compile(r"\d{4}-\d{1,2}-\d{1,2}")
_US_DATE = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")


def parse_date(value: str | None, column: str) -> date | None:
    """YYYY-MM-DD or MM/DD/YYYY. Anything else, like a two-digit year, is rejected rather than guessed."""
    text = clean(value)
    if not text:
        return None
    try:
        if _ISO_DATE.fullmatch(text):
            return datetime.strptime(text, "%Y-%m-%d").date()
        if _US_DATE.fullmatch(text):
            # Slash dates are month-first: values like 07/21/2026 can't be read any other way.
            return datetime.strptime(text, "%m/%d/%Y").date()
    except ValueError:
        raise RowError(f"{column} '{text}' is not a real date") from None
    raise RowError(f"{column} '{text}' is not a date we can read (use YYYY-MM-DD or MM/DD/YYYY)")


def parse_timestamp(value: str | None, column: str) -> datetime | None:
    """A file timestamp as naive UTC. Timestamps without a zone are Central time."""
    text = clean(value)
    if not text:
        return None
    parsed: datetime | None = None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y"):
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                pass
    if parsed is None:
        raise RowError(f"{column} '{text}' is not a timestamp we can read (use YYYY-MM-DDTHH:MM)")
    if parsed.tzinfo is not None:
        return parsed.astimezone(UTC).replace(tzinfo=None)
    return central_to_utc(parsed)


_CENT = Decimal("0.01")


def parse_money(value: str | None, column: str) -> Decimal | None:
    """'$27,118.42' -> Decimal('27118.42'). '(150.00)' is negative. Always exact decimals, never floats."""
    text = clean(value)
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    cleaned = text.strip("()").replace("$", "").replace(",", "").replace(" ", "")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        raise RowError(f"{column} '{text}' is not an amount") from None
    if not amount.is_finite():
        raise RowError(f"{column} '{text}' is not an amount")
    if amount.as_tuple().exponent < -2:
        raise RowError(f"{column} '{text}' has more than two decimal places")
    amount = amount.quantize(_CENT)
    return -amount if negative else amount


def fingerprint(*parts: object) -> str:
    """A stable hash identifying a record by its content."""
    payload = json.dumps([str(p) for p in parts], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()
