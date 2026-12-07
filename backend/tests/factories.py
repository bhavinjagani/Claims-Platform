"""Building hospital files for tests."""

import csv
import io
from datetime import datetime
from pathlib import Path

from app.models import Claim
from app.services.importing import UploadedFile, import_files
from app.services.importing.files import COLUMNS

DATA = Path(__file__).resolve().parents[2] / "data"
# Noon on 2026-12-06 in Central time: "today" in DECISIONS.md.
NOW = datetime(2026, 12, 6, 18, 0)


def sample_files() -> list[UploadedFile]:
    return [UploadedFile(p.name, p.read_bytes()) for p in sorted(DATA.glob("*.csv"))]


def csv_file(kind: str, *rows: dict, name: str | None = None) -> UploadedFile:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS[kind])
    writer.writeheader()
    for row in rows:
        writer.writerow({column: row.get(column, "") for column in COLUMNS[kind]})
    return UploadedFile(name or f"{kind}.csv", out.getvalue().encode())


HOSPITALS = csv_file("accounts", {"account_id": "H01", "hospital_name": "Prairie View", "city": "Plano", "state": "TX"})


def claim(**overrides) -> dict:
    row = {
        "account_id": "H01", "claim_number": "1001", "patient_ref": "PT-1", "payer_name": "Lone Star Health Plan",
        "date_of_service": "2026-08-01", "billed_amount": "1000.00", "expected_amount": "500.00",
        "denial_date": "2026-09-01", "denial_received_date": "2026-09-05", "denial_reason": "Coding mismatch",
        "status": "New", "next_follow_up": "", "created_at": "2026-09-06T10:00",
    }
    return row | overrides


def run(db, *files: UploadedFile, now: datetime = NOW):
    reports = import_files(db, list(files), user=None, now=now)
    db.expire_all()
    return {r.kind or r.filename: r for r in reports}


def get_claim(db, account_id: str, number: str) -> Claim:
    return db.query(Claim).filter_by(account_id=account_id, claim_number=number).one()
