from fastapi import APIRouter

from ...schemas import StatusChange
from ...services import claims as claims_service
from ..deps import CurrentUser, DbSession

router = APIRouter(prefix="/claims", tags=["claims"])


@router.get("")
def list_claims(db: DbSession):
    return claims_service.list_claims(db)


@router.get("/{claim_id}")
def get_claim(claim_id: int, db: DbSession):
    return claims_service.claim_detail(db, claim_id)


@router.post("/{claim_id}/status")
def change_status(claim_id: int, body: StatusChange, db: DbSession, user: CurrentUser):
    claim = claims_service.change_status(db, claim_id, body, user)
    return {"ok": True, "status": claim.status}
