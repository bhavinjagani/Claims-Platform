from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_is_public():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_claim_routes_require_authentication():
    response = client.get("/api/claims")
    assert response.status_code == 401
