from fastapi import APIRouter

from ...schemas import ActivityCreate, ActivityOut, ActivityUpdate
from ...services import activities as service
from ...services import audit
from ...services.claims import get_claim
from ...services.clock import today_central
from ..deps import CurrentUser, DbSession

# Work entries belong to a claim, so they live under /claims/{claim_id}/activities.
router = APIRouter(prefix="/claims/{claim_id}/activities", tags=["activities"])


def _one(db, claim_id: int, activity_id: int, user) -> ActivityOut:
    return next(a for a in service.list_activities(db, get_claim(db, claim_id), user) if a.id == activity_id)


@router.get("", response_model=list[ActivityOut])
def list_entries(claim_id: int, db: DbSession, user: CurrentUser):
    entries = service.list_activities(db, get_claim(db, claim_id), user)
    audit.record(db, audit.CLAIM_VIEWED, user, claim_id)  # notes are patient data, as on the claim page
    db.commit()
    return entries


@router.post("", response_model=ActivityOut, status_code=201)
def log_work(claim_id: int, body: ActivityCreate, db: DbSession, user: CurrentUser):
    """Log a call, email, chat or note. Optionally set the claim's next follow-up at the same time."""
    activity = service.add_activity(db, claim_id, body, user, today_central())
    return _one(db, claim_id, activity.id, user)


@router.put("/{activity_id}", response_model=ActivityOut)
def correct_entry(claim_id: int, activity_id: int, body: ActivityUpdate, db: DbSession, user: CurrentUser):
    """Correct an entry. The earlier version is kept."""
    service.correct_activity(db, claim_id, activity_id, body, user, today_central())
    return _one(db, claim_id, activity_id, user)
