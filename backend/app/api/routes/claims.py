from fastapi import APIRouter

from ...schemas import ClaimSummary, StatusChange
from ...services import claims as claims_service
from ...services.clock import today_central
from ...services.worklist import to_summary
from ..deps import CurrentUser, DbSession

router = APIRouter(prefix="/claims", tags=["claims"])


@router.get("", response_model=list[ClaimSummary])
def list_claims(db: DbSession, status: str | None = None, q: str | None = None):
    """All claims. Filter by status (or "Paid in full") and search by claim number, hospital or payer."""
    return [to_summary(s) for s in claims_service.list_claims(db, today_central(), status=status, search=q)]


@router.get("/{claim_id}")
def get_claim(claim_id: int, db: DbSession):
    detail = claims_service.claim_detail(db, claim_id, today_central())
    return {**detail, "summary": to_summary(detail["summary"])}


@router.post("/{claim_id}/status")
def change_status(claim_id: int, body: StatusChange, db: DbSession, user: CurrentUser):
    claim = claims_service.change_status(db, claim_id, body, user)
    return {"ok": True, "status": claim.status}
