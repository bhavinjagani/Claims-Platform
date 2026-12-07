"""Business rules shared by the importer and the API. See DECISIONS.md section 2."""

from datetime import date, timedelta

# An appeal must be filed within 180 calendar days of receiving the denial letter.
# The deadline day itself is the last day to file.
APPEAL_WINDOW = timedelta(days=180)

NEW = "New"
APPEALED = "Appealed"
IN_REVIEW = "In Review"
DENIED_FINAL = "Denied - Final"

# Statuses in the order a claim moves through them. "Paid" is not a status:
# it comes from payments, never from a file or a person.
STATUS_ORDER = {NEW: 0, APPEALED: 1, IN_REVIEW: 2, DENIED_FINAL: 3}
STATUSES = set(STATUS_ORDER)

OPEN_STATUSES = [NEW, APPEALED, IN_REVIEW]


def allowed_statuses(current: str) -> list[str]:
    """Where an analyst can move a claim from here. Any open status can go to any other or be
    closed; a closed claim can only be reopened (which needs a reason)."""
    if current == DENIED_FINAL:
        return OPEN_STATUSES
    return [s for s in [*OPEN_STATUSES, DENIED_FINAL] if s != current]


def reason_required(current: str, new: str) -> bool:
    """Closing a claim, or reopening one, must say why."""
    return new == DENIED_FINAL or current == DENIED_FINAL


# Dates before this are placeholders (01/01/1900, 1999-01-01), not real denial letters.
EARLIEST_PLAUSIBLE_DATE = date(2000, 1, 1)


def appeal_deadline(denial_received: date | None, denial_date: date | None) -> tuple[date | None, bool]:
    """(deadline, estimated).

    Without a usable received date, the deadline is estimated from the date on the
    letter: a letter can't arrive before it's dated, so that's the earliest it could be.
    """
    if denial_received:
        return denial_received + APPEAL_WINDOW, False
    if denial_date:
        return denial_date + APPEAL_WINDOW, True
    return None, False
