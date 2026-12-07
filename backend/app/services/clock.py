"""Business time. Our analysts and hospitals work in Central time, and the files carry no time zone.

Stored datetimes are naive UTC (see models.utcnow). Dates and timestamps read from
hospital files are Central time and are converted here.
"""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

CENTRAL = ZoneInfo("America/Chicago")


def now_utc() -> datetime:
    """Naive UTC, the form every datetime is stored in."""
    return datetime.now(UTC).replace(tzinfo=None)


def today_central(now: datetime | None = None) -> date:
    """Today's date in Central time. `now` is naive UTC; pass it to pin the clock in tests."""
    now = now or now_utc()
    return now.replace(tzinfo=UTC).astimezone(CENTRAL).date()


def central_to_utc(local: datetime) -> datetime:
    """A naive Central-time timestamp from a hospital file, as naive UTC."""
    return local.replace(tzinfo=CENTRAL).astimezone(UTC).replace(tzinfo=None)
