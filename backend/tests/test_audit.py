"""Audit log, request IDs and request logging. DECISIONS.md, "Security and patient data"."""

import json
import logging

import pytest

from app.api.routes import worklist as worklist_route
from app.models import AuditLog
from app.observability import JsonFormatter
from app.services import audit
from conftest import PASSWORD
from factories import HOSPITALS, claim, csv_file, get_claim, run


@pytest.fixture
def claim_id(db):
    run(db, HOSPITALS, csv_file("claims", claim(patient_ref="PT-98765")))
    return get_claim(db, "H01", "1001").id


def actions(db) -> list[tuple]:
    db.expire_all()
    return [(a.action, a.user_id, a.claim_id) for a in db.query(AuditLog).order_by(AuditLog.id)]


# --- Audit rows ---

def test_opening_a_claim_is_recorded_with_its_request_id(signed_in, db, user, claim_id):
    response = signed_in.get(f"/api/claims/{claim_id}")
    assert (audit.CLAIM_VIEWED, user.id, claim_id) in actions(db)
    row = db.query(AuditLog).filter_by(action=audit.CLAIM_VIEWED).one()
    assert row.request_id == response.headers["X-Request-ID"]


def test_changes_are_recorded(signed_in, db, user, claim_id):
    signed_in.post(f"/api/claims/{claim_id}/activities", json={"type": "Call", "activity_date": "2026-12-01", "text": "Called."})
    entry_id = signed_in.get(f"/api/claims/{claim_id}/activities").json()[0]["id"]
    signed_in.put(f"/api/claims/{claim_id}/activities/{entry_id}",
                  json={"type": "Call", "activity_date": "2026-12-01", "text": "Called payer.", "expected_revision": 1})
    signed_in.post(f"/api/claims/{claim_id}/status", json={"status": "Appealed", "appeal_filed_on": "2026-12-01"})
    recorded = [a for a in actions(db) if a[0] != audit.SIGNED_IN]
    assert recorded == [
        (audit.ACTIVITY_ADDED, user.id, claim_id),
        (audit.CLAIM_VIEWED, user.id, claim_id),
        (audit.ACTIVITY_CORRECTED, user.id, claim_id),
        (audit.STATUS_CHANGED, user.id, claim_id),
    ]


def test_a_refused_change_records_nothing(signed_in, db, claim_id):
    response = signed_in.post(f"/api/claims/{claim_id}/status", json={"status": "Appealed"})  # no filing date
    assert response.status_code == 400
    assert audit.STATUS_CHANGED not in [a[0] for a in actions(db)]


def test_imports_are_recorded(signed_in, db, user):
    files = {"files": ("accounts.csv", b"account_id,hospital_name,city,state\nH01,Prairie View,Plano,TX\n", "text/csv")}
    assert signed_in.post("/api/imports", files=files).status_code == 200
    assert (audit.FILES_IMPORTED, user.id, None) in actions(db)


def test_sign_in_failures_and_sign_out_are_recorded(client, db, user):
    client.post("/api/auth/login", json={"username": "analyst", "password": "wrong"})
    client.post("/api/auth/login", json={"username": "analyst", "password": PASSWORD})
    client.post("/api/auth/logout")
    assert actions(db) == [
        (audit.SIGN_IN_FAILED, None, None),  # no user: the username may be a mistyped password
        (audit.SIGNED_IN, user.id, None),
        (audit.SIGNED_OUT, user.id, None),
    ]


# --- Request IDs ---

def test_every_response_has_a_request_id(client):
    assert len(client.get("/api/health").headers["X-Request-ID"]) == 32


def test_a_safe_incoming_request_id_is_kept_and_an_unsafe_one_replaced(client):
    assert client.get("/api/health", headers={"X-Request-ID": "lb-123.abc"}).headers["X-Request-ID"] == "lb-123.abc"
    replaced = client.get("/api/health", headers={"X-Request-ID": "x\nFAKE LOG LINE"}).headers["X-Request-ID"]
    assert "FAKE" not in replaced


def test_an_unexpected_error_returns_a_reference_and_is_logged(signed_in, monkeypatch, caplog):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")
    monkeypatch.setattr(worklist_route, "build_worklist", broken)
    response = signed_in.get("/api/worklist")
    request_id = response.headers["X-Request-ID"]
    assert response.status_code == 500
    assert response.json()["detail"].endswith(f"give support this reference: {request_id}")
    error = next(r for r in caplog.records if r.getMessage() == "Unexpected error")
    assert error.exc_info and error.request_id == request_id


# --- Request log ---

def test_one_log_line_per_request_without_the_query_string(signed_in, user, caplog):
    caplog.set_level(logging.INFO, logger="app.requests")
    response = signed_in.get("/api/claims", params={"q": "PT-98765"})
    line = next(r for r in caplog.records if r.getMessage() == "request" and r.fields["path"] == "/api/claims")
    assert line.fields | {"ms": 0, "client": "-"} == {
        "method": "GET", "path": "/api/claims", "status": 200, "ms": 0, "user_id": user.id, "client": "-"}
    assert line.request_id == response.headers["X-Request-ID"]
    assert not any("PT-98765" in r.getMessage() for r in caplog.records if r.name.startswith("app"))


def test_json_log_lines():
    record = logging.LogRecord("app.requests", logging.INFO, __file__, 1, "request", None, None)
    record.request_id = "abc"
    record.fields = {"status": 200}
    entry = json.loads(JsonFormatter().format(record))
    assert entry["request_id"] == "abc" and entry["status"] == 200 and entry["message"] == "request"
