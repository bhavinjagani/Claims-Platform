"""Claims: listing, detail, status changes and work entries.

Status rules and activity corrections described in DECISIONS.md will be built here.
"""

from datetime import date

from sqlalchemy.orm import Session

from ..models import Account, Activity, Claim, Payment, User
from ..schemas import ActivityCreate, StatusChange
from .errors import NotFound, RuleViolation
from .rules import STATUSES
from .worklist import CLOSED, PAID, ClaimState, load_states


def get_claim(db: Session, claim_id: int) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFound("Claim not found")
    return claim


def list_claims(db: Session, today: date, status: str | None = None, search: str | None = None) -> list[ClaimState]:
    """All claims: open ones first by deadline (none last), then paid in full, then closed."""
    states = load_states(db, today)
    if status:
        states = [s for s in states if s.claim.status == status or s.payment_state == status]
    if search:
        # "H01/0001001", "0001001" and "1001" all find claim 1001, as in the importer.
        hospital, _, number = search.strip().upper().rpartition("/")
        needle = f"{hospital}/{number.lstrip('0')}" if hospital else number.lstrip("0") or number
        states = [
            s for s in states
            if needle in f"{s.claim.account_id}/{s.claim.claim_number}"
            or needle in (s.hospital_name or "").upper()
            or needle in (s.payer_name or "").upper()
        ]
    rank = {PAID: 1, CLOSED: 2}
    return sorted(
        states,
        key=lambda s: (rank.get(s.group, 0), s.claim.appeal_deadline or date.max, -s.balance, s.claim.id),
    )


def claim_detail(db: Session, claim_id: int, today: date) -> dict:
    claim = get_claim(db, claim_id)
    (state,) = load_states(db, today, claim_ids=[claim.id])
    payments = db.query(Payment).filter_by(claim_id=claim.id).order_by(Payment.payment_date.desc()).all()
    hospital = db.query(Account).filter_by(account_id=claim.account_id).first()
    activities = db.query(Activity).filter_by(claim_id=claim.id).order_by(Activity.activity_date.desc()).all()
    return {
        "claim": claim,
        "summary": state,
        "hospital": hospital,
        "payer": claim.payer,
        "received": state.received,
        "balance": state.balance,
        "activities": activities,
        "payments": payments,
    }


def change_status(db: Session, claim_id: int, change: StatusChange, user: User) -> Claim:
    claim = get_claim(db, claim_id)
    if change.status not in STATUSES:
        raise RuleViolation("Invalid status")
    if change.status == "Denied - Final" and not change.reason:
        raise RuleViolation("A reason is required to deny a claim finally")
    claim.status = change.status
    db.commit()
    return claim


def add_activity(db: Session, claim_id: int, entry: ActivityCreate, user: User) -> Activity:
    claim = get_claim(db, claim_id)
    activity = Activity(
        account_id=claim.account_id,
        claim_number=claim.claim_number,
        claim_id=claim.id,
        activity_date=entry.activity_date,
        type=entry.type,
        author=user.display_name,
        text=entry.text,
        source="app",
        created_by_id=user.id,
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity
