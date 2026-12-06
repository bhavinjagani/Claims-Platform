from fastapi import APIRouter, HTTPException, Request, Response

from ...config import settings
from ...schemas import LoginRequest
from ...services.auth import SESSION_TTL, authenticate, create_session, revoke_session
from ..deps import SESSION_COOKIE, CurrentUser, DbSession

# Public: these must work while signed out.
public_router = APIRouter(prefix="/auth", tags=["auth"])
# Protected: mounted behind the session check in app/api/router.py.
router = APIRouter(prefix="/auth", tags=["auth"])


@public_router.post("/login")
def login(body: LoginRequest, response: Response, db: DbSession):
    user = authenticate(db, body.username, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    response.set_cookie(
        SESSION_COOKIE,
        create_session(db, user),
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=int(SESSION_TTL.total_seconds()),
        path="/",
    )
    return {"id": user.id, "username": user.username, "display_name": user.display_name}


@public_router.post("/logout")
def logout(request: Request, response: Response, db: DbSession):
    revoke_session(db, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser):
    return {"id": user.id, "username": user.username, "display_name": user.display_name}
