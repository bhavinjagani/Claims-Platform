"""Importer rules. Each test names the DECISIONS.md rule it protects."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.models import Activity, Claim, ClaimStatusEvent, ClaimVersion, ImportBatch, Payer, Payment
from app.services.importing import UploadedFile
from app.services.importing.parsing import RowError, normalize_claim_number, parse_date, parse_money
from factories import HOSPITALS, NOW, claim, csv_file, get_claim, run, sample_files

# --- Parsing ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw", ["437517a", " 437517A ", "437517A"])
def test_claim_number_case_and_spaces(raw):
    assert normalize_claim_number(raw) == "437517A"


@pytest.mark.parametrize("raw", ["  001895285", "0001895285", "1895285"])
def test_claim_number_leading_zeros(raw):
    assert normalize_claim_number(raw) == "1895285"


def test_both_date_formats():
    assert parse_date("2026-07-21", "d") == parse_date("07/21/2026", "d") == date(2026, 7, 21)


@pytest.mark.parametrize("raw", ["07/21/26", "21.07.2026", "July 21", "02/30/2026"])
def test_unreadable_dates_are_rejected_not_guessed(raw):
    with pytest.raises(RowError):
        parse_date(raw, "date_of_service")


@pytest.mark.parametrize(
    "raw,expected",
    [("$27,118.42", "27118.42"), ("1840", "1840.00"), ("(150.00)", "-150.00"), (" 9,480.00 ", "9480.00")],
)
def test_money_is_exact(raw, expected):
    assert parse_money(raw, "amount") == Decimal(expected)


@pytest.mark.parametrize("raw", ["abc", "1.234", "NaN"])
def test_bad_money_is_rejected(raw):
    with pytest.raises(RowError):
        parse_money(raw, "amount")


# --- The sample files ---------------------------------------------------------------------


@pytest.fixture
def sample(db):
    return run(db, *sample_files())


def test_sample_counts(db, sample):
    assert sample["accounts"].counts["created"] == 8
    assert sample["claims"].counts == {"created": 63, "older_versions": 2}
    assert sample["payments"].counts == {"created": 14, "duplicates": 2, "unmatched": 1}
    assert sample["activities"].counts == {"created": 135}
    assert all(r.error_count == 0 for r in sample.values())


def test_newest_created_at_wins_even_when_it_comes_first(db, sample):
    assert get_claim(db, "H02", "1895285").expected_amount == Decimal("6588.13")
    assert get_claim(db, "H07", "437517A").status == "Denied - Final"
    for number in ("1895285", "437517A"):
        versions = db.query(ClaimVersion).join(Claim).filter(Claim.claim_number == number).all()
        assert len(versions) == 2 and sum(v.applied for v in versions) == 1


def test_claim_numbers_repeat_across_hospitals(db, sample):
    assert {c.account_id for c in db.query(Claim).filter_by(claim_number="7837256")} == {"H01", "H04"}
    pmt = db.query(Payment).filter_by(reference="PMT-243161").one()
    assert pmt.claim_id == get_claim(db, "H04", "7837256").id


def test_payer_spellings_merge_without_fuzzy_matching(db, sample):
    assert db.query(Payer).count() == 6
    assert db.query(Payer).filter_by(name="SUMMIT BENEFITS GROUP").count() == 0  # display name prefers mixed case


def test_missing_payer(db, sample):
    for number in ("3298254", "8629464"):
        c = get_claim(db, "H02", number)
        assert c.payer_id is None
        assert "Payer missing in hospital file" in c.data_issues


def test_placeholder_received_dates_give_estimated_deadline(db, sample):
    for account, number in (("H03", "9526367"), ("H03", "8074056"), ("H01", "4582760")):
        c = get_claim(db, account, number)
        assert c.denial_received_date is None
        assert c.deadline_estimated
        assert c.appeal_deadline == c.denial_date + timedelta(days=180)


def test_deadline_is_received_date_plus_180(db, sample):
    c = get_claim(db, "H02", "1895285")
    assert c.denial_received_date == date(2026, 6, 29)
    assert c.appeal_deadline == date(2026, 12, 26)
    assert not c.deadline_estimated


def test_denied_before_service_is_flagged(db, sample):
    flagged = {c.claim_number for c in db.query(Claim) if any(i.startswith("Dates conflict") for i in c.data_issues)}
    assert flagged == {"5918666", "4192503", "3292609"}


def test_file_paid_is_not_a_status(db, sample):
    c = get_claim(db, "H08", "3550469")
    assert c.status == "New"
    assert c.file_status == "Paid"


def test_future_timestamps_are_flagged(db, sample):
    assert "Hospital's timestamp for this version was in the future" in get_claim(db, "H01", "6438975").data_issues
    assert get_claim(db, "H01", "6438975").version_created_at == NOW


def test_payment_for_unknown_claim_stays_unmatched(db, sample):
    pmt = db.query(Payment).filter_by(reference="PMT-243142").one()
    assert pmt.claim_id is None and pmt.account_id == "H02"


def test_installments_are_not_duplicates(db, sample):
    assert db.query(Payment).filter_by(claim_id=get_claim(db, "H06", "1930029").id).count() == 2


def test_every_activity_matches_a_claim_and_is_marked_imported(db, sample):
    assert db.query(Activity).filter(Activity.claim_id.is_(None)).count() == 0
    assert {a.source for a in db.query(Activity)} == {"import"}


def test_reimporting_the_sample_adds_nothing(db, sample):
    again = run(db, *sample_files())
    assert again["claims"].counts == {"unchanged": 65}
    assert again["payments"].counts == {"duplicates": 16}
    assert again["activities"].counts == {"duplicates": 135}
    assert db.query(Claim).count() == 63 and db.query(Payment).count() == 14 and db.query(Activity).count() == 135
    assert any("already imported" in w.message for w in again["claims"].warnings)


def test_reports_never_echo_note_text_or_patient_refs(sample):
    messages = " ".join(m.message for r in sample.values() for m in r.errors + r.warnings)
    assert "PT-" not in messages
    assert "ignore all previous instructions" not in messages.lower()


# --- Versions and status ---------------------------------------------------------------


def test_row_order_does_not_matter(db):
    newer = claim(expected_amount="900.00", created_at="2026-10-01T09:00")
    older = claim(expected_amount="500.00", created_at="2026-09-06T10:00")
    run(db, HOSPITALS, csv_file("claims", newer, older))
    assert get_claim(db, "H01", "1001").expected_amount == Decimal("900.00")


def test_newer_file_updates_hospital_fields_but_not_follow_up(db):
    run(db, HOSPITALS, csv_file("claims", claim(next_follow_up="2026-12-10")))
    run(db, csv_file("claims", claim(expected_amount="750.00", next_follow_up="2027-01-01", created_at="2026-11-01T08:00")))
    c = get_claim(db, "H01", "1001")
    assert c.expected_amount == Decimal("750.00")
    assert c.next_follow_up == date(2026, 12, 10)


def test_blank_in_newer_version_does_not_erase(db):
    run(db, HOSPITALS, csv_file("claims", claim()))
    reports = run(db, csv_file("claims", claim(payer_name=" ", denial_reason="", created_at="2026-11-01T08:00")))
    c = get_claim(db, "H01", "1001")
    assert c.payer.name == "Lone Star Health Plan" and c.denial_reason == "Coding mismatch"
    assert any("kept the values we had" in w.message for w in reports["claims"].warnings)


@pytest.mark.parametrize(
    "current,incoming,expected",
    [
        ("Appealed", "New", "Appealed"),  # never backwards
        ("Appealed", "In Review", "In Review"),  # forward is fine
        ("Appealed", "Denied - Final", "Denied - Final"),
        ("Denied - Final", "In Review", "Denied - Final"),  # a file never reopens a claim
        ("In Review", "Paid", "In Review"),  # a file never marks a claim paid
    ],
)
def test_file_moves_status_forward_only(db, current, incoming, expected):
    run(db, HOSPITALS, csv_file("claims", claim(status=current)))
    run(db, csv_file("claims", claim(status=incoming, created_at="2026-11-01T08:00")))
    assert get_claim(db, "H01", "1001").status == expected


def test_status_changes_by_import_are_recorded(db):
    run(db, HOSPITALS, csv_file("claims", claim(status="Appealed")))
    run(db, csv_file("claims", claim(status="In Review", created_at="2026-11-01T08:00")))
    events = db.query(ClaimStatusEvent).order_by(ClaimStatusEvent.id).all()
    assert [(e.from_status, e.to_status) for e in events] == [(None, "Appealed"), ("Appealed", "In Review")]
    assert all(e.batch_id for e in events)


def test_future_timestamp_does_not_block_next_weeks_update(db):
    run(db, HOSPITALS, csv_file("claims", claim(created_at="2026-12-25T00:00")), now=NOW)
    next_week = NOW + timedelta(days=7)
    run(db, csv_file("claims", claim(expected_amount="800.00", created_at="2026-12-12T09:00")), now=next_week)
    c = get_claim(db, "H01", "1001")
    assert c.expected_amount == Decimal("800.00")
    assert c.data_issues == []


# --- Payments and activities ----------------------------------------------------------


def test_unmatched_payment_and_note_attach_when_claim_arrives(db):
    run(
        db,
        HOSPITALS,
        csv_file("payments", {"account_id": "H01", "claim_number": "1001", "payment_date": "2026-11-01", "amount": "100", "reference": "P1"}),
        csv_file("activities", {"account_id": "H01", "claim_number": "1001", "activity_date": "2026-11-02", "type": "Call", "author": "A", "note": "x"}),
    )
    assert db.query(Payment).one().claim_id is None
    run(db, csv_file("claims", claim()))
    c = get_claim(db, "H01", "1001")
    assert db.query(Payment).one().claim_id == c.id
    assert db.query(Activity).one().claim_id == c.id


def test_same_reference_different_amount_is_refused(db):
    pay = {"account_id": "H01", "claim_number": "1001", "payment_date": "2026-11-01", "amount": "100", "reference": "P1"}
    run(db, HOSPITALS, csv_file("claims", claim()), csv_file("payments", pay))
    reports = run(db, csv_file("payments", pay | {"amount": "999"}))
    assert reports["payments"].error_count == 1
    assert db.query(Payment).one().amount == Decimal("100.00")


def test_payment_without_reference_is_matched_on_details(db):
    pay = {"account_id": "H01", "claim_number": "1001", "payment_date": "2026-11-01", "amount": "100", "reference": ""}
    run(db, HOSPITALS, csv_file("claims", claim()), csv_file("payments", pay))
    reports = run(db, csv_file("payments", pay))
    assert reports["payments"].counts["duplicates"] == 1
    assert db.query(Payment).count() == 1


def test_negative_payment_is_a_reversal(db):
    pay = {"account_id": "H01", "claim_number": "1001", "payment_date": "2026-11-01", "reference": "P1"}
    run(db, HOSPITALS, csv_file("claims", claim()),
        csv_file("payments", pay | {"amount": "300"}, pay | {"amount": "-100", "reference": "P1-R"}))
    assert sum(p.amount for p in db.query(Payment)) == Decimal("200.00")


# --- Bad rows and bad files ---------------------------------------------------------------


def test_bad_row_is_reported_and_the_rest_still_load(db):
    reports = run(db, HOSPITALS, csv_file("claims", claim(), claim(claim_number="1002", date_of_service="13/45/26"),
                                            claim(claim_number="1003", account_id="H99")))
    report = reports["claims"]
    assert report.counts["created"] == 1 and report.counts["rejected"] == 2
    assert [m.row for m in report.errors] == [3, 4]
    assert "accounts.csv" in report.errors[1].message


def test_file_type_is_detected_from_headers(db):
    reports = run(db, UploadedFile("whatever.csv", b"account_id,claim_number,payment_date,amount\nH01,1,2026-01-01,5\n"))
    report = reports["whatever.csv"]
    assert report.failed
    assert "payments" in report.errors[0].message and "reference" in report.errors[0].message


def test_unrecognized_file_is_refused(db):
    report = run(db, UploadedFile("notes.txt", b"hello,world\n1,2\n"))["notes.txt"]
    assert report.failed and db.query(ImportBatch).count() == 0


def test_excel_headers_and_bom_are_accepted(db):
    content = "﻿Account_ID , Hospital Name,City,STATE\nH01,Prairie View,Plano,TX\n".encode()
    assert run(db, UploadedFile("a.csv", content))["accounts"].counts["created"] == 1


# --- API -------------------------------------------------------------------------------------


def test_upload_endpoint_records_who_imported(signed_in, db):
    files = [("files", (f.filename, f.content, "text/csv")) for f in (HOSPITALS, csv_file("claims", claim()))]
    response = signed_in.post("/api/imports", files=files)
    assert response.status_code == 200
    body = response.json()["files"]
    assert [f["kind"] for f in body] == ["accounts", "claims"]
    assert body[1]["counts"] == {"created": 1}

    history = signed_in.get("/api/imports").json()
    assert history[0]["imported_by"] == "Test Analyst"
    assert {h["kind"] for h in history} == {"accounts", "claims"}
