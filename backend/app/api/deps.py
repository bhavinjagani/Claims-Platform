"""Dependencies shared by every route.

Use the Annotated aliases in route signatures:

    def my_route(db: DbSession, user: CurrentUser): ...
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..services.auth import user_for_token

SESSION_COOKIE = "session"

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: DbSession) -> User:
    # Every failure gives the same 401, so callers can't tell "expired" from "never existed".
    user = user_for_token(db, request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    request.state.user_id = user.id  # for the request log line
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
