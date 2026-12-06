from fastapi import APIRouter

from ...models import Account
from ..deps import DbSession

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("")
def list_accounts(db: DbSession):
    return db.query(Account).order_by(Account.hospital_name).all()
