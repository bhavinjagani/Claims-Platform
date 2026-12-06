"""Money recovered. Monthly, by-hospital and by-payer breakdowns will be built here."""

from decimal import Decimal

from sqlalchemy.orm import Session

from ..models import Payment


def recovery_summary(db: Session) -> dict:
    payments = db.query(Payment).all()
    matched = sum((p.amount for p in payments if p.claim_id), Decimal("0"))
    unmatched = sum((p.amount for p in payments if not p.claim_id), Decimal("0"))
    return {"matched_recovered": matched, "unmatched_payments": unmatched, "payment_count": len(payments)}
