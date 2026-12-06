"""Passwords and server-side sessions.

The browser holds a random token in an httpOnly cookie. The database stores only
the SHA-256 hash of that token, so a leaked database cannot be used to sign in.
Deleting the row ends the session immediately (logout, deactivated user).

Cookie handling lives in the API layer (app/api/deps.py, app/api/routes/auth.py);
this module only deals with users, tokens and the database.
"""

import hashlib
import secrets
from datetime import timedelta

from passlib.context import CryptContext
from sqlalchemy.orm import Session

from ..models import User, UserSession, utcnow

SESSION_TTL = timedelta(hours=8)

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
# Verified against when the username doesn't exist, so a wrong username takes as
# long as a wrong password and response time doesn't reveal which usernames exist.
_DUMMY_HASH = pwd_context.hash(secrets.token_urlsafe(16))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.query(User).filter_by(username=username.strip().lower()).first()
    if user is None:
        pwd_context.verify(password, _DUMMY_HASH)
        return None
    if not user.is_active or not pwd_context.verify(password, user.password_hash):
        return None
    return user


def create_session(db: Session, user: User) -> str:
    now = utcnow()
    # Housekeeping: drop this user's expired sessions so the table doesn't grow forever.
    db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.expires_at <= now).delete()
    token = secrets.token_urlsafe(32)  # 256 bits from the OS CSPRNG
    db.add(UserSession(token_hash=hash_token(token), user_id=user.id, created_at=now, expires_at=now + SESSION_TTL))
    db.commit()
    return token


def revoke_session(db: Session, token: str | None) -> None:
    if token:
        db.query(UserSession).filter(UserSession.token_hash == hash_token(token)).delete()
        db.commit()


def user_for_token(db: Session, token: str | None) -> User | None:
    """The active user behind a session token, or None if the token is missing, unknown or expired."""
    if not token:
        return None
    session = db.query(UserSession).filter(UserSession.token_hash == hash_token(token)).first()
    if session is None or session.expires_at <= utcnow():
        return None
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None
    return user
