from fastapi import APIRouter

from ...schemas import AiTextOut, ClaimSummary, StatusChange, StatusChangeResult, StatusEventOut
from ...services import claims as claims_service
from ...services import audit, rules
from ...services.ai import claim_summary
from ...services.clock import today_central
from ...services.activities import list_activities
from ...services.status import change_status, status_history
from ...services.worklist import load_states, to_summary
from ..deps import CurrentUser, DbSession

router = APIRouter(prefix="/claims", tags=["claims"])


@router.get("", response_model=list[ClaimSummary])
def list_claims(db: DbSession, status: str | None = None, q: str | None = None):
    """All claims. Filter by status (or "Paid in full") and search by claim number, hospital or payer."""
    return [to_summary(s) for s in claims_service.list_claims(db, today_central(), status=status, search=q)]


@router.get("/{claim_id}")
def get_claim(claim_id: int, db: DbSession, user: CurrentUser):
    detail = claims_service.claim_detail(db, claim_id, today_central())
    claim = detail["claim"]
    # The claim page shows the patient reference and work notes: record who opened it.
    audit.record(db, audit.CLAIM_VIEWED, user, claim.id)
    db.commit()
    return {
        **detail,
        "summary": to_summary(detail["summary"]),
        "activities": list_activities(db, claim, user),
        "status_history": [StatusEventOut(**e) for e in status_history(db, claim.id)],
        # The UI offers only these moves; the server enforces the same rules.
        "allowed_statuses": rules.allowed_statuses(claim.status),
    }


@router.post("/{claim_id}/status", response_model=StatusChangeResult)
def update_status(claim_id: int, body: StatusChange, db: DbSession, user: CurrentUser):
    today = today_central()
    warnings = change_status(db, claim_id, body, user, today)
    (state,) = load_states(db, today, claim_ids=[claim_id])
    return StatusChangeResult(summary=to_summary(state), warnings=warnings)


@router.get("/{claim_id}/ai-summary", response_model=AiTextOut)
def get_ai_summary(claim_id: int, db: DbSession, user: CurrentUser):
    """The saved AI summary, if any, and whether the claim changed since. Never calls the model."""
    return claim_summary(db, claim_id, today_central(), user, write=False)


@router.post("/{claim_id}/ai-summary", response_model=AiTextOut)
def write_ai_summary(claim_id: int, db: DbSession, user: CurrentUser):
    """Ask the model for a summary, unless the saved one is still current."""
    summary = claim_summary(db, claim_id, today_central(), user, write=True)
    audit.record(db, audit.AI_SUMMARY_WRITTEN, user, claim_id)
    db.commit()
    return summary
