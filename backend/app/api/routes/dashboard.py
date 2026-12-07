from fastapi import APIRouter, Query

from ...schemas import DashboardOut
from ...services.clock import today_central
from ...services.dashboard import recovery_dashboard
from ..deps import DbSession

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def dashboard(db: DbSession, months: int = Query(12, ge=1, le=36)):
    """Money recovered: this month, by month, by hospital and by payer."""
    return recovery_dashboard(db, today_central(), months=months)
