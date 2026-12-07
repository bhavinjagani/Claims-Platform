"""Today's worklist. DECISIONS.md, "Today's worklist" and "Paid"."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.services.worklist import ATTENTION, FOLLOW_UP, NOT_APPEALED, PAID_IN_FULL, PARTIALLY_PAID, build_worklist, load_states
from factories import HOSPITALS, claim, csv_file, get_claim, run, sample_files

TODAY = date(2026, 12, 6)


def received_for_deadline(deadline: date) -> str:
    """The denial_received_date that gives this appeal deadline."""
    return (deadline - timedelta(days=180)).isoformat()


def state_of(db, account_id: str, number: str, today: date = TODAY):
    claim_id = get_claim(db, account_id, number).id
    (state,) = load_states(db, today, claim_ids=[claim_id])
    return state


# --- The sample -------------------------------------------------------------------------


@pytest.fixture
def sample(db):
    run(db, *sample_files())
    return build_worklist(db, TODAY)


def test_sample_groups_match_decisions(sample):
    assert len(sample.groups[ATTENTION]) == 1
    assert len(sample.groups[NOT_APPEALED]) == 25
    assert len(sample.groups[FOLLOW_UP]) == 18
    assert sample.waiting_count == 11


def test_missed_deadline_needs_attention_and_is_not_closed(sample):
    (state,) = sample.groups[ATTENTION]
    assert (state.claim.account_id, state.claim.claim_number) == ("H06", "4192503")
    assert state.claim.status == "New"
    assert state.days_left == -14
    assert "passed 14 days ago" in state.reason


def test_not_yet_appealed_is_soonest_deadline_then_largest_balance(sample):
    keys = [(s.claim.appeal_deadline, -s.balance) for s in sample.groups[NOT_APPEALED]]
    assert keys == sorted(keys)


def test_follow_ups_are_largest_balance_first(sample):
    balances = [s.balance for s in sample.groups[FOLLOW_UP]]
    assert balances == sorted(balances, reverse=True)


def test_paid_in_full_and_closed_claims_are_off_the_list(sample):
    on_list = {s.claim.claim_number for group in sample.groups.values() for s in group}
    assert "7657979" not in on_list  # Appealed, but paid in full on Nov 25
    assert "437517A" not in on_list  # Denied - Final


def test_balance_comes_from_payments_not_promises(db, sample):
    state = state_of(db, "H05", "3601158")  # rep promised $5,000; $3,200 arrived
    assert state.received == Decimal("3200.00")
    assert state.balance == Decimal("6280.00")
    assert state.payment_state == PARTIALLY_PAID


def test_installments_add_up_to_paid_in_full(db, sample):
    assert state_of(db, "H06", "1930029").payment_state == PAID_IN_FULL


def test_file_paid_without_money_is_flagged(db, sample):
    state = state_of(db, "H08", "3550469")
    assert state.group == NOT_APPEALED or state.group == ATTENTION
    assert any("says Paid" in issue for issue in state.issues)


def test_money_on_closed_claim_is_flagged(db, sample):
    state = state_of(db, "H03", "4275786")
    assert state.received == Decimal("2150.00")
    assert state.claim.status == "Denied - Final"
    assert any("Denied - Final" in issue for issue in state.issues)


# --- Rules on small examples ---------------------------------------------------------------


def test_deadline_day_is_the_last_day_to_file(db):
    run(db, HOSPITALS, csv_file("claims",
        claim(claim_number="1", denial_received_date=received_for_deadline(TODAY)),
        claim(claim_number="2", denial_received_date=received_for_deadline(TODAY - timedelta(days=1)))))
    today_state, yesterday_state = state_of(db, "H01", "1"), state_of(db, "H01", "2")
    assert (today_state.group, today_state.days_left, today_state.reason) == (NOT_APPEALED, 0, "Appeal due today")
    assert (yesterday_state.group, yesterday_state.days_left) == (ATTENTION, -1)


def test_days_left_is_calculated_against_today(db):
    run(db, HOSPITALS, csv_file("claims", claim(denial_received_date=received_for_deadline(TODAY + timedelta(days=10)))))
    assert state_of(db, "H01", "1001", today=TODAY).days_left == 10
    assert state_of(db, "H01", "1001", today=TODAY + timedelta(days=3)).days_left == 7


def test_same_deadline_goes_largest_balance_first(db):
    received = received_for_deadline(TODAY + timedelta(days=30))
    run(db, HOSPITALS, csv_file("claims",
        claim(claim_number="small", expected_amount="100", denial_received_date=received),
        claim(claim_number="big", expected_amount="900", denial_received_date=received)))
    assert [s.claim.claim_number for s in build_worklist(db, TODAY).groups[NOT_APPEALED]] == ["BIG", "SMALL"]


def test_no_deadline_needs_attention(db):
    run(db, HOSPITALS, csv_file("claims", claim(denial_date="", denial_received_date="")))
    state = state_of(db, "H01", "1001")
    assert state.group == ATTENTION
    assert "No appeal deadline" in state.reason


@pytest.mark.parametrize(
    "follow_up,group",
    [(TODAY - timedelta(days=2), FOLLOW_UP), (TODAY, FOLLOW_UP), (None, FOLLOW_UP), (TODAY + timedelta(days=1), "waiting")],
)
def test_filed_claims_by_follow_up_date(db, follow_up, group):
    run(db, HOSPITALS, csv_file("claims", claim(status="Appealed", next_follow_up=follow_up.isoformat() if follow_up else "")))
    assert state_of(db, "H01", "1001").group == group


def test_filed_claim_ignores_its_passed_deadline(db):
    """The deadline only drives priority while a claim is New."""
    run(db, HOSPITALS, csv_file("claims", claim(status="In Review", next_follow_up=TODAY.isoformat(),
                                                 denial_received_date="2026-01-02")))
    assert state_of(db, "H01", "1001").group == FOLLOW_UP


# --- API ----------------------------------------------------------------------------------


def test_worklist_endpoint(signed_in, db):
    run(db, HOSPITALS, csv_file("claims", claim(denial_received_date=received_for_deadline(date.today() + timedelta(days=30)))))
    body = signed_in.get("/api/worklist").json()
    assert [g["key"] for g in body["groups"]] == [ATTENTION, NOT_APPEALED, FOLLOW_UP]
    (item,) = body["groups"][1]["claims"]
    assert item["hospital_name"] == "Prairie View"
    assert item["payer_name"] == "Lone Star Health Plan"
    assert item["balance"] == "500.00"  # money as an exact string


def test_all_claims_search(signed_in, db):
    run(db, HOSPITALS, csv_file("claims", claim(claim_number="1001"), claim(claim_number="2002", payer_name="Summit")))
    assert [c["claim_number"] for c in signed_in.get("/api/claims", params={"q": "summit"}).json()] == ["2002"]
    assert [c["claim_number"] for c in signed_in.get("/api/claims", params={"q": "H01/0001001"}).json()] == ["1001"]
