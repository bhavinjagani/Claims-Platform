"""Who viewed or changed what, and when. See DECISIONS.md, "Security and patient data".

Append-only: nothing in the app updates or deletes audit rows. Each row says who, which claim,
what kind of action, when, and the request ID that finds the matching log lines. The details of a
change live in the claim's own history (status events, activity revisions, import batches), so
the audit log never holds note text or patient details.

Changes are recorded in the same transaction as the change: if the change fails, so does its row.
Read the log with `python show_audit.py`.
"""

from sqlalchemy.orm import Session

from ..models import AuditLog, User
from ..observability import current_request_id

CLAIM_VIEWED = "claim.viewed"
STATUS_CHANGED = "claim.status_changed"
ACTIVITY_ADDED = "activity.added"
ACTIVITY_CORRECTED = "activity.corrected"
AI_SUMMARY_WRITTEN = "claim.ai_summary_written"
AI_NARRATIVE_WRITTEN = "dashboard.ai_narrative_written"
FILES_IMPORTED = "import.files"
SIGNED_IN = "auth.signed_in"
SIGN_IN_FAILED = "auth.sign_in_failed"  # no user: the username may be a mistyped password
SIGNED_OUT = "auth.signed_out"


def record(db: Session, action: str, user: User | None, claim_id: int | None = None) -> None:
    """Add an audit row to the current transaction. The caller commits."""
    db.add(AuditLog(user_id=user.id if user else None, claim_id=claim_id, action=action, request_id=current_request_id()))
