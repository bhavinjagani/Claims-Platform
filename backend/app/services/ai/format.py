"""How facts are written in prompts. Checks parse amounts back out in the same format."""

from datetime import date
from decimal import Decimal


def money(value: Decimal | int | float | None) -> str:
    if value is None:
        return "unknown"
    value = Decimal(value)
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def day(value: date | None) -> str:
    return f"{value:%b} {value.day}, {value.year}" if value else "unknown"


def month(key: str) -> str:
    """"2026-11" -> "November 2026"."""
    year, number = key.split("-")
    return date(int(year), int(number), 1).strftime("%B %Y")


def days(n: int) -> str:
    return f"{n} day" if n == 1 else f"{n} days"
