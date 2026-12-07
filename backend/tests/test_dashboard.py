"""Money recovered. DECISIONS.md, "Money recovered".

Expected sample figures were computed straight from the CSVs (unique references, matched by
hospital + normalized claim number), not from the app's own code.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.services.dashboard import last_months, recovery_dashboard
from factories import HOSPITALS, claim, csv_file, run, sample_files

TODAY = date(2026, 12, 6)


@pytest.fixture
def sample(db):
    run(db, *sample_files())
    return recovery_dashboard(db, TODAY)


def test_totals_reconcile_with_deposits(sample):
    assert sample["total_recovered"] == Decimal("104782.69")
    assert sample["unmatched_total"] == Decimal("1500.00")
    assert sample["unmatched_count"] == 1
    assert sample["deposits_total"] == Decimal("106282.69")


def test_this_month_and_last_month(sample):
    assert sample["this_month"] == {"month": "2026-12", "recovered": Decimal("0.00"), "payments": 0}
    assert sample["last_month"]["month"] == "2026-11"
    assert sample["last_month"]["recovered"] == Decimal("99078.19")


def test_by_month_covers_twelve_months_including_empty_ones(sample):
    months = {row["month"]: row["recovered"] for row in sample["by_month"]}
    assert list(months) == last_months(TODAY, 12)
    assert months["2026-10"] == Decimal("5704.50")
    assert months["2026-11"] == Decimal("99078.19")
    assert months["2026-01"] == Decimal("0.00")
    assert sum(months.values()) == sample["total_recovered"]


def test_every_hospital_is_listed_and_adds_up(sample):
    rows = {row["account_id"]: row for row in sample["by_hospital"]}
    assert len(rows) == 8
    assert rows["H07"]["recovered"] == rows["H08"]["recovered"] == Decimal("0.00")
    assert rows["H01"]["recovered"] == Decimal("46855.03")
    assert rows["H02"]["unmatched"] == Decimal("1500.00")  # PMT-243142 stays with its hospital
    assert sum(r["recovered"] for r in rows.values()) == sample["total_recovered"]
    assert sample["by_hospital"][0]["account_id"] == "H01"  # largest first


def test_every_payer_is_listed_including_unknown(sample):
    names = [row["name"] for row in sample["by_payer"]]
    assert len(names) == 7 and "Unknown payer" in names
    assert sum(r["recovered"] for r in sample["by_payer"]) == sample["total_recovered"]


def test_money_on_a_closed_claim_counts(sample):
    h03 = next(r for r in sample["by_hospital"] if r["account_id"] == "H03")
    assert h03["recovered"] == Decimal("24700.44")  # includes $2,150 on Denied - Final H03/4275786


def test_still_owed_is_open_claims_only(sample, db):
    from app.services.worklist import CLOSED, PAID, load_states

    expected = sum(s.balance for s in load_states(db, TODAY) if s.group not in (PAID, CLOSED))
    assert sample["still_owed"] == expected
    assert sum(r["still_owed"] for r in sample["by_hospital"]) == expected


def test_reversal_reduces_recovered(db):
    pay = {"account_id": "H01", "claim_number": "1001", "payment_date": "2026-11-01"}
    run(db, HOSPITALS, csv_file("claims", claim()),
        csv_file("payments", pay | {"amount": "300", "reference": "P1"}, pay | {"amount": "-100", "reference": "P1-R"}))
    assert recovery_dashboard(db, TODAY)["total_recovered"] == Decimal("200.00")


def test_months_cross_the_year_boundary():
    assert last_months(date(2027, 2, 10), 4) == ["2026-11", "2026-12", "2027-01", "2027-02"]


def test_dashboard_endpoint(signed_in, db):
    run(db, *sample_files())
    body = signed_in.get("/api/dashboard").json()
    assert body["total_recovered"] == "104782.69"
    assert len(body["by_month"]) == 12
    assert signed_in.get("/api/dashboard", params={"months": 99}).status_code == 422
