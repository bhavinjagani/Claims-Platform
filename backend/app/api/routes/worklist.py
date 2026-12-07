from fastapi import APIRouter

from ...schemas import WorklistOut
from ...services.clock import today_central
from ...services.worklist import build_worklist, to_worklist_out
from ..deps import DbSession

router = APIRouter(prefix="/worklist", tags=["worklist"])


@router.get("", response_model=WorklistOut)
def todays_worklist(db: DbSession):
    """Today's claims to work, in priority order. "Today" is Central time."""
    return to_worklist_out(build_worklist(db, today_central()))
