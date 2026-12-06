from fastapi import APIRouter

from ...schemas import ActivityCreate
from ...services import claims as claims_service
from ..deps import CurrentUser, DbSession

# Work entries belong to a claim, so they live under /claims/{claim_id}/activities.
router = APIRouter(prefix="/claims/{claim_id}/activities", tags=["activities"])


@router.post("")
def add_activity(claim_id: int, body: ActivityCreate, db: DbSession, user: CurrentUser):
    return claims_service.add_activity(db, claim_id, body, user)
