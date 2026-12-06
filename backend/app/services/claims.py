"""Claims: listing, detail, status changes and work entries.

Moved out of main.py unchanged in behavior. The worklist ordering, status rules
and activity corrections described in DECISIONS.md will be built here.
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from ..models import Account, Activity, Claim, Payment, User
from ..schemas import ActivityCreate, StatusChange
from .errors import NotFound, RuleViolation

STATUSES = {"New", "Appealed", "In Review", "Denied - Final"}


def get_claim(db: Session, claim_id: int) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFound("Claim not found")
    return claim


def list_claims(db: Session) -> list[Claim]:
    return db.query(Claim).order_by(Claim.appeal_deadline, Claim.expected_amount.desc()).all()


def claim_detail(db: Session, claim_id: int) -> dict:
    claim = get_claim(db, claim_id)
    payments = db.query(Payment).filter_by(claim_id=claim.id).order_by(Payment.payment_date.desc()).all()
    received = sum((p.amount for p in payments), Decimal("0"))
    hospital = db.query(Account).filter_by(account_id=claim.account_id).first()
    activities = db.query(Activity).filter_by(claim_id=claim.id).order_by(Activity.activity_date.desc()).all()
    return {
        "claim": claim,
        "hospital": hospital,
        "payer": claim.payer,
        "received": received,
        "balance": max(claim.expected_amount - received, Decimal("0")),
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
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity
