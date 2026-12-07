from fastapi import APIRouter, HTTPException, Request, Response

from ...config import settings
from ...schemas import LoginRequest
from ...services import audit
from ...services.auth import SESSION_TTL, authenticate, create_session, revoke_session, user_for_token
from ..deps import SESSION_COOKIE, CurrentUser, DbSession

# Public: these must work while signed out.
public_router = APIRouter(prefix="/auth", tags=["auth"])
# Protected: mounted behind the session check in app/api/router.py.
router = APIRouter(prefix="/auth", tags=["auth"])


@public_router.post("/login")
def login(body: LoginRequest, response: Response, db: DbSession):
    user = authenticate(db, body.username, body.password)
    if user is None:
        audit.record(db, audit.SIGN_IN_FAILED, None)
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid username or password")
    audit.record(db, audit.SIGNED_IN, user)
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
    token = request.cookies.get(SESSION_COOKIE)
    user = user_for_token(db, token)
    if user is not None:
        audit.record(db, audit.SIGNED_OUT, user)
        db.commit()
    revoke_session(db, token)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: CurrentUser):
    return {"id": user.id, "username": user.username, "display_name": user.display_name}
