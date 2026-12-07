"""Changing a claim's status, and its history. See DECISIONS.md, "Statuses" and "Appeal deadline".

- Analysts move a claim between New, Appealed and In Review freely.
- Denied - Final closes a claim and needs a reason. Reopening a closed claim needs one too.
- "Paid" is not a status: it comes from payments.
- Moving to Appealed needs the filing date, and warns (doesn't refuse) if it's after the deadline:
  the appeal was filed either way, and the record should say what happened.
- Every change records who, when, from, to and why.
"""

from datetime import date

from sqlalchemy.orm import Session

from ..models import ClaimStatusEvent, ImportBatch, User
from ..schemas import StatusChange
from . import audit, rules
from .claims import get_claim
from .errors import Conflict, RuleViolation


def change_status(db: Session, claim_id: int, change: StatusChange, user: User, today: date) -> list[str]:
    """Apply the change and return warnings for the analyst. Raises RuleViolation or Conflict."""
    claim = get_claim(db, claim_id)
    current, new = claim.status, change.status
    reason = (change.reason or "").strip() or None
    warnings: list[str] = []

    if change.expected_status is not None and change.expected_status != current:
        raise Conflict(f"Someone changed this claim to {current} while you were looking at it. Reload and try again.")
    if new not in rules.STATUSES:
        raise RuleViolation("Choose New, Appealed, In Review or Denied - Final. Paid is set by the payments received.")
    if new == current:
        raise RuleViolation(f"The claim is already {current}")
    if new not in rules.allowed_statuses(current):
        raise RuleViolation(f"A claim can't move from {current} to {new}")
    if rules.reason_required(current, new) and not reason:
        raise RuleViolation("Reopening a closed claim needs a reason" if current == rules.DENIED_FINAL
                            else "Closing a claim as Denied - Final needs a reason")

    if change.next_follow_up is not None and change.next_follow_up < today:
        raise RuleViolation("The next follow-up date can't be in the past")

    filed_on = None
    if new == rules.APPEALED:
        filed_on = change.appeal_filed_on
        if filed_on is None:
            raise RuleViolation("Enter the date the appeal was filed")
        if filed_on > today:
            raise RuleViolation("The filing date can't be in the future")
        if claim.denial_date and filed_on < claim.denial_date:
            raise RuleViolation("The filing date is before the claim was denied")
        if claim.appeal_deadline and filed_on > claim.appeal_deadline:
            late = (filed_on - claim.appeal_deadline).days
            warnings.append(
                f"Filed {late} day{'s' if late != 1 else ''} after the appeal deadline "
                f"({claim.appeal_deadline:%b %d, %Y}). The payer may refuse it as late."
            )

    # Everything is checked; only now change the claim.
    if new == rules.APPEALED:
        claim.appeal_filed_on = filed_on
    elif new == rules.NEW:
        claim.appeal_filed_on = None  # New means the appeal isn't filed
    if change.next_follow_up is not None:
        claim.next_follow_up = change.next_follow_up
    db.add(ClaimStatusEvent(
        claim_id=claim.id, from_status=current, to_status=new, reason=reason,
        appeal_filed_on=filed_on, user_id=user.id,
    ))
    claim.status = new
    audit.record(db, audit.STATUS_CHANGED, user, claim.id)
    db.commit()
    return warnings


def status_history(db: Session, claim_id: int) -> list[dict]:
    """Newest first. Imports are shown by file name, analysts by name."""
    rows = (
        db.query(ClaimStatusEvent, User.display_name, ImportBatch.filename)
        .outerjoin(User, User.id == ClaimStatusEvent.user_id)
        .outerjoin(ImportBatch, ImportBatch.id == ClaimStatusEvent.batch_id)
        .filter(ClaimStatusEvent.claim_id == claim_id)
        .order_by(ClaimStatusEvent.created_at.desc(), ClaimStatusEvent.id.desc())
        .all()
    )
    return [
        {
            "id": event.id,
            "from_status": event.from_status,
            "to_status": event.to_status,
            "reason": event.reason,
            "appeal_filed_on": event.appeal_filed_on,
            "changed_by": name or (f"Import of {filename}" if filename else "System"),
            "changed_at": event.created_at,
        }
        for event, name, filename in rows
    ]
