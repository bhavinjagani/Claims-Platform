from fastapi import APIRouter, Query

from ...schemas import AiTextOut, DashboardOut
from ...services import audit
from ...services.ai import dashboard_narrative
from ...services.clock import today_central
from ...services.dashboard import recovery_dashboard
from ..deps import CurrentUser, DbSession

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def dashboard(db: DbSession, months: int = Query(12, ge=1, le=36)):
    """Money recovered: this month, by month, by hospital and by payer."""
    return recovery_dashboard(db, today_central(), months=months)


@router.get("/narrative", response_model=AiTextOut)
def get_narrative(db: DbSession, user: CurrentUser):
    """The saved AI narrative, if any, and whether the money changed since. Never calls the model."""
    return dashboard_narrative(db, today_central(), user, write=False)


@router.post("/narrative", response_model=AiTextOut)
def write_narrative(db: DbSession, user: CurrentUser):
    """Ask the model for a narrative, unless the saved one is still current."""
    narrative = dashboard_narrative(db, today_central(), user, write=True)
    audit.record(db, audit.AI_NARRATIVE_WRITTEN, user)
    db.commit()
    return narrative
