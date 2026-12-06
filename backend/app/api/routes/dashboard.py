from fastapi import APIRouter

from ...services.dashboard import recovery_summary
from ..deps import DbSession

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(db: DbSession):
    return recovery_summary(db)
