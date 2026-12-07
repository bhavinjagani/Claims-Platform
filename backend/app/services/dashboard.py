"""Money recovered. See DECISIONS.md, "Money recovered".

- Recovered means payments received, by payment date. Notes and promises never count.
- Months follow the payment date, which hospitals send in Central time.
- Negative payments are reversals and reduce the total.
- Money on a closed claim counts: the money is real.
- Unmatched payments (no claim yet) are shown separately, so recovered + unmatched
  reconciles with what was deposited. They can be placed by hospital, not by payer.
- Every hospital and payer is listed, including those with $0.
"""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Account, Claim, Payer, Payment
from .worklist import CLOSED, PAID, load_states

ZERO = Decimal("0.00")
UNKNOWN_PAYER = "Unknown payer"


def _money(value) -> Decimal:
    # SQLite returns sums as floats; round back to exact cents.
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def month_key(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def last_months(today: date, count: int) -> list[str]:
    """The `count` months ending with today's month, oldest first."""
    year, month = today.year, today.month
    keys = []
    for _ in range(count):
        keys.append(f"{year}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return keys[::-1]


def recovery_dashboard(db: Session, today: date, months: int = 12) -> dict:
    # Payments grouped in SQL by hospital, payer and day: rows grow with days, not payments.
    matched = (
        db.query(Payment.account_id, Claim.payer_id, Payment.payment_date,
                 func.sum(Payment.amount), func.count(Payment.id))
        .join(Claim, Claim.id == Payment.claim_id)
        .group_by(Payment.account_id, Claim.payer_id, Payment.payment_date)
        .all()
    )
    unmatched = (
        db.query(Payment.account_id, Payment.payment_date, func.sum(Payment.amount), func.count(Payment.id))
        .filter(Payment.claim_id.is_(None))
        .group_by(Payment.account_id, Payment.payment_date)
        .all()
    )

    by_month: dict[str, Decimal] = defaultdict(lambda: ZERO)
    count_by_month: dict[str, int] = defaultdict(int)
    by_hospital: dict[str, Decimal] = defaultdict(lambda: ZERO)
    by_payer: dict[int | None, Decimal] = defaultdict(lambda: ZERO)
    recovered = ZERO
    for account_id, payer_id, day, amount, count in matched:
        amount = _money(amount)
        recovered += amount
        by_month[month_key(day)] += amount
        count_by_month[month_key(day)] += count
        by_hospital[account_id] += amount
        by_payer[payer_id] += amount

    unmatched_total, unmatched_count = ZERO, 0
    unmatched_by_month: dict[str, Decimal] = defaultdict(lambda: ZERO)
    unmatched_by_hospital: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for account_id, day, amount, count in unmatched:
        amount = _money(amount)
        unmatched_total += amount
        unmatched_count += count
        unmatched_by_month[month_key(day)] += amount
        unmatched_by_hospital[account_id] += amount

    # Still owed on open claims, for context next to what's been recovered.
    owed_by_hospital: dict[str, Decimal] = defaultdict(lambda: ZERO)
    owed_by_payer: dict[int | None, Decimal] = defaultdict(lambda: ZERO)
    for state in load_states(db, today):
        if state.group not in (PAID, CLOSED):
            owed_by_hospital[state.claim.account_id] += state.balance
            owed_by_payer[state.claim.payer_id] += state.balance

    this_month = month_key(today)
    previous_month = last_months(today, 2)[0]

    hospitals = [
        {
            "account_id": a.account_id,
            "name": a.hospital_name,
            "recovered": by_hospital[a.account_id],
            "unmatched": unmatched_by_hospital[a.account_id],
            "still_owed": owed_by_hospital[a.account_id],
        }
        for a in db.query(Account)
    ]
    payers = [
        {"payer_id": p.id, "name": p.name, "recovered": by_payer[p.id], "still_owed": owed_by_payer[p.id]}
        for p in db.query(Payer)
    ]
    if by_payer[None] or owed_by_payer[None] or db.query(Claim.id).filter(Claim.payer_id.is_(None)).first():
        payers.append({"payer_id": None, "name": UNKNOWN_PAYER, "recovered": by_payer[None], "still_owed": owed_by_payer[None]})

    largest_first = lambda row: (-row["recovered"], -row["still_owed"], row["name"])  # noqa: E731
    return {
        "today": today,
        "this_month": {"month": this_month, "recovered": by_month[this_month], "payments": count_by_month[this_month]},
        "last_month": {"month": previous_month, "recovered": by_month[previous_month], "payments": count_by_month[previous_month]},
        "total_recovered": recovered,
        "unmatched_total": unmatched_total,
        "unmatched_count": unmatched_count,
        "deposits_total": recovered + unmatched_total,
        "still_owed": sum(owed_by_hospital.values(), ZERO),
        "by_month": [
            {"month": m, "recovered": by_month[m], "unmatched": unmatched_by_month[m], "payments": count_by_month[m]}
            for m in last_months(today, months)
        ],
        "by_hospital": sorted(hospitals, key=largest_first),
        "by_payer": sorted(payers, key=largest_first),
    }
