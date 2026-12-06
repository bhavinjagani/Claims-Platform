import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Account, Payer, Claim, Payment, Activity
from .errors import NotFound


def normalize_claim_number(value: str) -> str:
    return value.strip().upper().lstrip("0") or "0"


def normalize_payer(value: str) -> str:
    collapsed = " ".join((value or "").split())
    return collapsed.casefold()


def parse_date(value: str) -> date | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unsupported date: {value}")


def parse_money(value: str) -> Decimal:
    cleaned = (value or "").strip().replace("$", "").replace(",", "")
    if not cleaned:
        return Decimal("0")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"Invalid money value: {value}")


def import_accounts(db: Session, path: str) -> dict:
    count = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            account_id = row["account_id"].strip()
            existing = db.query(Account).filter_by(account_id=account_id).first()
            if not existing:
                db.add(Account(account_id=account_id, hospital_name=row["hospital_name"].strip(), city=row["city"].strip(), state=row["state"].strip()))
                count += 1
    db.commit()
    return {"created": count}


def import_claims(db: Session, path: str) -> dict:
    created = updated = skipped = 0
    warnings = []
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            account_id = row["account_id"].strip()
            raw_number = row["claim_number"].strip()
            claim_number = normalize_claim_number(raw_number)
            if not db.query(Account).filter_by(account_id=account_id).first():
                warnings.append(f"Unknown hospital {account_id}; claim {raw_number} skipped")
                skipped += 1
                continue

            payer_name = " ".join((row.get("payer_name") or "").split())
            payer = None
            if payer_name:
                payer = db.query(Payer).filter(func.lower(func.trim(Payer.name)) == normalize_payer(payer_name)).first()
                if not payer:
                    payer = Payer(name=payer_name)
                    db.add(payer)
                    db.flush()

            denial_received = parse_date(row.get("denial_received_date", ""))
            denial_date = parse_date(row.get("denial_date", ""))
            today = date.today()
            estimated = False
            if not denial_received or denial_received.year < 2000 or denial_received > today:
                denial_received = denial_date
                estimated = bool(denial_date)
            deadline = None
            if denial_received:
                deadline = denial_received.fromordinal(denial_received.toordinal() + 180)

            claim = db.query(Claim).filter_by(account_id=account_id, claim_number=claim_number).first()
            if not claim:
                claim = Claim(account_id=account_id, claim_number=claim_number, raw_claim_number=raw_number)
                db.add(claim)
                created += 1

            incoming_status = row.get("status", "").strip()
            if not claim.id:
                claim.status = "New" if incoming_status in ("", "Paid") else incoming_status
            claim.patient_ref = row["patient_ref"].strip()
            claim.payer_id = payer.id if payer else None
            claim.date_of_service = parse_date(row.get("date_of_service", ""))
            claim.billed_amount = parse_money(row.get("billed_amount", "0"))
            claim.expected_amount = parse_money(row.get("expected_amount", "0"))
            claim.denial_date = denial_date
            claim.denial_received_date = denial_received
            claim.appeal_deadline = deadline
            claim.deadline_estimated = estimated
            claim.denial_reason = row.get("denial_reason", "").strip() or None
            claim.next_follow_up = parse_date(row.get("next_follow_up", ""))
            claim.raw_claim_number = raw_number
            if claim.date_of_service and denial_date and denial_date < claim.date_of_service:
                claim.date_flags = "Dates conflict — confirm with hospital"

    db.commit()
    return {"created": created, "updated": updated, "skipped": skipped, "warnings": warnings}


def import_payments(db: Session, path: str) -> dict:
    created = duplicates = unmatched = 0
    conflicts = []
    seen: dict[tuple[str, str], Decimal] = {
        (payment.account_id, payment.reference): payment.amount
        for payment in db.query(Payment).all()
        if payment.reference
    }
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            account_id = row["account_id"].strip()
            claim_number = normalize_claim_number(row["claim_number"])
            reference = row.get("reference", "").strip().upper() or None
            amount = parse_money(row["amount"])
            payment_date = parse_date(row["payment_date"])
            if not payment_date:
                conflicts.append(f"Missing payment date for {account_id}/{row['claim_number']}")
                continue

            if reference:
                key = (account_id, reference)
                if key in seen:
                    if seen[key] != amount:
                        conflicts.append(f"Payment reference conflict: {reference}")
                    else:
                        duplicates += 1
                    continue

            claim = db.query(Claim).filter_by(account_id=account_id, claim_number=claim_number).first()
            db.add(Payment(account_id=account_id, claim_number=claim_number, claim_id=claim.id if claim else None, payment_date=payment_date, amount=amount, reference=reference))
            if reference:
                seen[(account_id, reference)] = amount
            created += 1
            if not claim:
                unmatched += 1
    db.commit()
    return {"created": created, "duplicates": duplicates, "unmatched": unmatched, "conflicts": conflicts}


def import_activities(db: Session, path: str) -> dict:
    created = duplicates = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            account_id = row["account_id"].strip()
            claim_number = normalize_claim_number(row["claim_number"])
            claim = db.query(Claim).filter_by(account_id=account_id, claim_number=claim_number).first()
            activity = Activity(account_id=account_id, claim_number=claim_number, claim_id=claim.id if claim else None, activity_date=parse_date(row["activity_date"]), type=row["type"].strip(), author=row["author"].strip(), text=row["note"].strip())
            existing = db.query(Activity).filter_by(account_id=account_id, claim_number=claim_number, activity_date=activity.activity_date, author=activity.author, text=activity.text).first()
            if existing:
                duplicates += 1
            else:
                db.add(activity)
                created += 1
    db.commit()
    return {"created": created, "duplicates": duplicates}


# The four hospital files, in the order they must be loaded.
IMPORTERS = {
    "accounts": import_accounts,
    "claims": import_claims,
    "payments": import_payments,
    "activities": import_activities,
}


def import_file(db: Session, kind: str, path: str) -> dict:
    if kind not in IMPORTERS:
        raise NotFound("Unknown import type")
    return IMPORTERS[kind](db, path)
