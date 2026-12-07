"""Status changes. DECISIONS.md, "Statuses" and "Appeal deadline"."""

from datetime import date, timedelta

import pytest

from app.models import ClaimStatusEvent
from app.schemas import StatusChange
from app.services.errors import Conflict, RuleViolation
from app.services.status import change_status, status_history
from app.services.worklist import FOLLOW_UP, WAITING, load_states
from factories import HOSPITALS, claim, csv_file, get_claim, run

TODAY = date(2026, 12, 6)
# claim() defaults: denied 2026-09-01, received 2026-09-05, so the deadline is 2027-03-04.
DEADLINE = date(2027, 3, 4)


@pytest.fixture
def claim_id(db):
    run(db, HOSPITALS, csv_file("claims", claim()))
    return get_claim(db, "H01", "1001").id


def move(db, claim_id, user, status, today=TODAY, **fields):
    warnings = change_status(db, claim_id, StatusChange(status=status, **fields), user, today)
    db.expire_all()
    return warnings


def status_of(db, claim_id):
    return get_claim(db, "H01", "1001").status


# --- Open statuses ---------------------------------------------------------------------


def test_open_statuses_move_freely_and_are_recorded(db, user, claim_id):
    move(db, claim_id, user, "In Review")
    move(db, claim_id, user, "New")
    assert status_of(db, claim_id) == "New"
    event = db.query(ClaimStatusEvent).order_by(ClaimStatusEvent.id.desc()).first()
    assert (event.from_status, event.to_status, event.user_id) == ("In Review", "New", user.id)


@pytest.mark.parametrize("status", ["Paid", "Closed", ""])
def test_paid_and_unknown_statuses_are_refused(db, user, claim_id, status):
    with pytest.raises(RuleViolation):
        move(db, claim_id, user, status)


def test_same_status_is_refused(db, user, claim_id):
    with pytest.raises(RuleViolation, match="already New"):
        move(db, claim_id, user, "New")


# --- Appealed and the filing date --------------------------------------------------------


def test_appealed_needs_a_filing_date(db, user, claim_id):
    with pytest.raises(RuleViolation, match="date the appeal was filed"):
        move(db, claim_id, user, "Appealed")
    assert status_of(db, claim_id) == "New"


def test_appeal_filed_on_time(db, user, claim_id):
    assert move(db, claim_id, user, "Appealed", appeal_filed_on=TODAY) == []
    assert get_claim(db, "H01", "1001").appeal_filed_on == TODAY


def test_appeal_filed_after_deadline_is_recorded_with_a_warning(db, user, claim_id):
    late = DEADLINE + timedelta(days=3)
    (warning,) = move(db, claim_id, user, "Appealed", today=late, appeal_filed_on=late)
    assert "3 days after the appeal deadline" in warning
    assert status_of(db, claim_id) == "Appealed"


def test_deadline_day_itself_is_on_time(db, user, claim_id):
    assert move(db, claim_id, user, "Appealed", today=DEADLINE, appeal_filed_on=DEADLINE) == []


@pytest.mark.parametrize("filed_on", [TODAY + timedelta(days=1), date(2026, 8, 31)])
def test_impossible_filing_dates_are_refused(db, user, claim_id, filed_on):
    with pytest.raises(RuleViolation):
        move(db, claim_id, user, "Appealed", appeal_filed_on=filed_on)


def test_back_to_new_clears_the_filing_date(db, user, claim_id):
    move(db, claim_id, user, "Appealed", appeal_filed_on=TODAY)
    move(db, claim_id, user, "New")
    assert get_claim(db, "H01", "1001").appeal_filed_on is None


# --- Closing and reopening ------------------------------------------------------------------


def test_final_denial_needs_a_reason(db, user, claim_id):
    with pytest.raises(RuleViolation, match="needs a reason"):
        move(db, claim_id, user, "Denied - Final", reason="   ")
    move(db, claim_id, user, "Denied - Final", reason="Payer upheld denial on second level appeal")
    assert status_of(db, claim_id) == "Denied - Final"


def test_reopening_needs_a_reason(db, user, claim_id):
    move(db, claim_id, user, "Denied - Final", reason="Upheld")
    with pytest.raises(RuleViolation, match="Reopening"):
        move(db, claim_id, user, "In Review")
    move(db, claim_id, user, "In Review", reason="Payer agreed to reprocess after call")
    assert status_of(db, claim_id) == "In Review"


# --- Follow-up, conflicts and history --------------------------------------------------------


def test_setting_a_follow_up_takes_the_claim_off_todays_list(db, user, claim_id):
    move(db, claim_id, user, "Appealed", appeal_filed_on=TODAY)
    (state,) = load_states(db, TODAY, claim_ids=[claim_id])
    assert state.group == FOLLOW_UP  # appealed, no follow-up set yet

    move(db, claim_id, user, "In Review", next_follow_up=TODAY + timedelta(days=14))
    (state,) = load_states(db, TODAY, claim_ids=[claim_id])
    assert state.group == WAITING


def test_follow_up_in_the_past_is_refused(db, user, claim_id):
    with pytest.raises(RuleViolation, match="past"):
        move(db, claim_id, user, "In Review", next_follow_up=TODAY - timedelta(days=1))


def test_stale_page_gets_a_conflict(db, user, claim_id):
    move(db, claim_id, user, "In Review")
    with pytest.raises(Conflict):
        move(db, claim_id, user, "Denied - Final", reason="x", expected_status="New")
    assert status_of(db, claim_id) == "In Review"


def test_refused_change_records_nothing(db, user, claim_id):
    before = db.query(ClaimStatusEvent).count()
    with pytest.raises(RuleViolation):
        move(db, claim_id, user, "Denied - Final")
    assert db.query(ClaimStatusEvent).count() == before


def test_history_shows_who_and_why(db, user, claim_id):
    move(db, claim_id, user, "Denied - Final", reason="Upheld")
    history = status_history(db, claim_id)
    assert [(h["from_status"], h["to_status"]) for h in history] == [("New", "Denied - Final"), (None, "New")]
    assert history[0]["changed_by"] == "Test Analyst" and history[0]["reason"] == "Upheld"
    assert history[1]["changed_by"] == "Import of claims.csv"


# --- API ----------------------------------------------------------------------------------------


def test_status_endpoint(signed_in, claim_id):
    response = signed_in.post(f"/api/claims/{claim_id}/status",
                              json={"status": "Appealed", "appeal_filed_on": date.today().isoformat(), "expected_status": "New"})
    assert response.status_code == 200
    assert response.json()["summary"]["status"] == "Appealed"

    detail = signed_in.get(f"/api/claims/{claim_id}").json()
    assert detail["allowed_statuses"] == ["New", "In Review", "Denied - Final"]
    assert detail["status_history"][0]["changed_by"] == "Test Analyst"


def test_status_endpoint_errors(signed_in, claim_id):
    assert signed_in.post(f"/api/claims/{claim_id}/status", json={"status": "Paid"}).status_code == 400
    conflict = signed_in.post(f"/api/claims/{claim_id}/status", json={"status": "In Review", "expected_status": "Appealed"})
    assert conflict.status_code == 409
    assert "Reload" in conflict.json()["detail"]
