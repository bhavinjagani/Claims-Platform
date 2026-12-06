import re
from datetime import timedelta

import pytest
from fastapi.routing import APIRoute

from app.api.deps import SESSION_COOKIE
from app.services.auth import hash_token
from app.main import app
from app.models import UserSession, utcnow
from conftest import PASSWORD

# The only routes that work without a session. Everything else must return 401.
PUBLIC_ROUTES = {
    ("GET", "/api/health"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
}


def api_routes():
    """Every (method, path) the app serves, read from FastAPI so new routes are covered automatically."""
    return sorted(
        (method, route.path)
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in route.methods
    )


def fill_path_params(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)  # /api/claims/{claim_id} -> /api/claims/1


# --- Every route is protected -------------------------------------------------


@pytest.mark.parametrize("method,path", [r for r in api_routes() if r not in PUBLIC_ROUTES])
def test_route_rejects_request_without_session(client, method, path):
    response = client.request(method, fill_path_params(path))
    assert response.status_code == 401, f"{method} {path} is reachable without signing in"


@pytest.mark.parametrize("method,path", [r for r in api_routes() if r not in PUBLIC_ROUTES])
def test_route_rejects_forged_session(client, method, path):
    client.cookies.set(SESSION_COOKIE, "1")  # the attack that worked when the cookie held the user id
    response = client.request(method, fill_path_params(path))
    assert response.status_code == 401, f"{method} {path} accepted a forged cookie"


def test_public_route_list_is_not_stale():
    missing = PUBLIC_ROUTES - set(api_routes())
    assert not missing, f"PUBLIC_ROUTES lists routes that no longer exist: {missing}"


def test_health_is_public(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# --- Signing in ----------------------------------------------------------------


def test_login_sets_httponly_session_cookie(client, user):
    response = client.post("/api/auth/login", json={"username": "analyst", "password": PASSWORD})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert client.get("/api/auth/me").json()["username"] == "analyst"


def test_login_is_case_insensitive_on_username(client, user):
    response = client.post("/api/auth/login", json={"username": "  Analyst ", "password": PASSWORD})
    assert response.status_code == 200


@pytest.mark.parametrize("username,password", [("analyst", "wrong"), ("nobody", PASSWORD)])
def test_bad_credentials_get_the_same_answer(client, user, username, password):
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"
    assert SESSION_COOKIE not in response.cookies


def test_database_stores_only_a_hash_of_the_token(signed_in, db):
    token = signed_in.cookies[SESSION_COOKIE]
    stored = db.query(UserSession).one()
    assert stored.token_hash == hash_token(token)
    assert stored.token_hash != token


# --- Session lifetime ------------------------------------------------------------


def test_expired_session_is_rejected(signed_in, db):
    db.query(UserSession).update({UserSession.expires_at: utcnow() - timedelta(seconds=1)})
    db.commit()
    assert signed_in.get("/api/auth/me").status_code == 401


def test_logout_revokes_the_session_on_the_server(signed_in, db):
    token = signed_in.cookies[SESSION_COOKIE]
    assert signed_in.post("/api/auth/logout").status_code == 200
    assert db.query(UserSession).count() == 0

    # Replaying the old cookie must fail: this is why sessions live in the database.
    signed_in.cookies.set(SESSION_COOKIE, token)
    assert signed_in.get("/api/auth/me").status_code == 401


def test_logout_without_session_is_harmless(client):
    assert client.post("/api/auth/logout").status_code == 200


def test_deactivated_user_loses_access_immediately(signed_in, user, db):
    user = db.merge(user)
    user.is_active = False
    db.commit()
    assert signed_in.get("/api/auth/me").status_code == 401


def test_deactivated_user_cannot_sign_in(client, user, db):
    user = db.merge(user)
    user.is_active = False
    db.commit()
    response = client.post("/api/auth/login", json={"username": "analyst", "password": PASSWORD})
    assert response.status_code == 401
