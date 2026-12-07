"""claims.csv: denied claims, sent again and again as hospitals update them.

Rules (DECISIONS.md, "claims.csv" and "What an import can do to a status"):
- Every row is kept as a ClaimVersion. The version with the newest created_at wins,
  whatever the order of rows or files; older versions are history.
- A newer version may change only the hospital's fields. A blank value doesn't erase one we have.
- Status and next follow-up come from the file only when a claim first arrives. After that a
  file can move a status forward, never back, never out of Denied - Final, and never to Paid.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from ...models import Activity, Claim, ClaimStatusEvent, ClaimVersion, Payer, Payment
from .. import rules
from .context import ImportContext
from .parsing import (
    RowError,
    clean,
    collapse_spaces,
    fingerprint,
    normalize_claim_number,
    parse_date,
    parse_money,
    parse_timestamp,
    payer_match_key,
    required,
)

FILE_PAID = "Paid"

_STATUS_SPELLINGS = {
    "new": rules.NEW,
    "appealed": rules.APPEALED,
    "in review": rules.IN_REVIEW,
    "denied - final": rules.DENIED_FINAL,
    "denied-final": rules.DENIED_FINAL,
    "denied final": rules.DENIED_FINAL,
    "paid": FILE_PAID,
}

ISSUE_DATES_CONFLICT = "Dates conflict — confirm with hospital: denied before the date of service"
ISSUE_DEADLINE_ESTIMATED = "Denial received date missing or unusable — deadline estimated from the denial date"
ISSUE_NO_DEADLINE = "No denial dates — deadline can't be calculated"
ISSUE_NO_PAYER = "Payer missing in hospital file"
ISSUE_FUTURE_TIMESTAMP = "Hospital's timestamp for this version was in the future"


@dataclass
class ClaimRow:
    """One claims.csv row, parsed. None means the cell was blank (or an unusable placeholder)."""

    account_id: str
    claim_number: str
    patient_ref: str | None
    payer_name: str | None
    date_of_service: date | None
    billed_amount: Decimal | None
    expected_amount: Decimal | None
    denial_date: date | None
    denial_received_date: date | None
    denial_reason: str | None
    status: str | None
    next_follow_up: date | None
    created_at: datetime | None


def parse_status(value: str | None) -> str | None:
    text = collapse_spaces(value).lower().replace("–", "-").replace("—", "-")
    if not text:
        return None
    if text not in _STATUS_SPELLINGS:
        raise RowError(f"status '{clean(value)}' is not one we know (New, Appealed, In Review, Denied - Final)")
    return _STATUS_SPELLINGS[text]


def parse_claim_row(row: dict, today: date, warn) -> ClaimRow:
    account_id = required(row, "account_id").upper()
    claim_number = normalize_claim_number(row.get("claim_number"))
    label = f"{account_id}/{claim_number}"

    received = parse_date(row.get("denial_received_date"), "denial_received_date")
    if received and not (rules.EARLIEST_PLAUSIBLE_DATE <= received <= today):
        warn(f"{label}: denial_received_date {received.isoformat()} looks like a placeholder; treated as missing")
        received = None

    try:
        status = parse_status(row.get("status"))
    except RowError as e:
        warn(f"{label}: {e.message}; status not taken from this row")
        status = None

    return ClaimRow(
        account_id=account_id,
        claim_number=claim_number,
        patient_ref=clean(row.get("patient_ref")) or None,
        payer_name=collapse_spaces(row.get("payer_name")) or None,
        date_of_service=parse_date(row.get("date_of_service"), "date_of_service"),
        billed_amount=parse_money(row.get("billed_amount"), "billed_amount"),
        expected_amount=parse_money(row.get("expected_amount"), "expected_amount"),
        denial_date=parse_date(row.get("denial_date"), "denial_date"),
        denial_received_date=received,
        denial_reason=collapse_spaces(row.get("denial_reason")) or None,
        status=status,
        next_follow_up=parse_date(row.get("next_follow_up"), "next_follow_up"),
        created_at=parse_timestamp(row.get("created_at"), "created_at"),
    )


def import_claims(ctx: ImportContext, rows) -> None:
    payers = PayerDirectory(ctx)
    for row_number, row in rows:
        warn = lambda message, n=row_number: ctx.report.warn(n, message)  # noqa: E731
        try:
            if "__error__" in row:
                raise RowError(row["__error__"])
            parsed = parse_claim_row(row, ctx.today, warn)
            if not ctx.hospital_exists(parsed.account_id):
                raise RowError(f"Unknown hospital {parsed.account_id}; import the hospitals file (accounts.csv) first")
            if parsed.expected_amount is not None and parsed.expected_amount < 0:
                raise RowError("expected_amount is negative")
        except RowError as e:
            ctx.report.error(row_number, e.message)
            continue

        label = f"{parsed.account_id}/{parsed.claim_number}"
        # When this version counts as created. A wrong clock in the hospital's system
        # (a timestamp in the future) must not block a real update next week.
        future = parsed.created_at is not None and parsed.created_at > ctx.now
        if parsed.created_at is None:
            warn(f"{label}: created_at is blank; this version is treated as sent now")
        elif future:
            warn(f"{label}: created_at is in the future; this version is treated as sent now")
        effective_created_at = ctx.now if parsed.created_at is None or future else parsed.created_at

        raw = {k: v for k, v in row.items()}
        version_key = fingerprint(raw)
        claim = ctx.find_claim(parsed.account_id, parsed.claim_number)

        if claim is None:
            if parsed.expected_amount is None:
                ctx.report.error(row_number, f"{label}: expected_amount is blank; a new claim needs it")
                continue
            claim = _create_claim(ctx, parsed, payers, effective_created_at, future, warn)
            applied = True
            ctx.report.counts["created"] += 1
        elif ctx.db.query(ClaimVersion.id).filter_by(claim_id=claim.id, fingerprint=version_key).first():
            ctx.report.counts["unchanged"] += 1  # this exact row was imported before
            continue
        elif claim.version_created_at is None or effective_created_at > claim.version_created_at:
            _apply_newer_version(ctx, claim, parsed, payers, effective_created_at, future, warn)
            applied = True
            ctx.report.counts["updated"] += 1
        else:
            applied = False
            ctx.report.counts["older_versions"] += 1
            warn(f"{label}: an equal or newer version is already on file; this one is kept as history only")

        ctx.db.add(
            ClaimVersion(
                claim_id=claim.id,
                batch_id=ctx.batch.id,
                row_number=row_number,
                raw=raw,
                fingerprint=version_key,
                source_created_at=parsed.created_at,
                effective_created_at=effective_created_at,
                applied=applied,
            )
        )
        ctx.db.flush()


def _create_claim(ctx: ImportContext, parsed: ClaimRow, payers: "PayerDirectory", created_at, future, warn) -> Claim:
    label = f"{parsed.account_id}/{parsed.claim_number}"
    status = parsed.status if parsed.status in rules.STATUSES else rules.NEW
    if parsed.status == FILE_PAID:
        warn(f"{label}: file says Paid; only payments mark a claim paid, so it starts as New")

    claim = Claim(
        account_id=parsed.account_id,
        claim_number=parsed.claim_number,
        expected_amount=parsed.expected_amount,
        status=status,
        next_follow_up=parsed.next_follow_up,
    )
    _set_hospital_fields(claim, parsed, payers, created_at)
    _update_data_issues(claim, future, warn)
    ctx.db.add(claim)
    ctx.db.flush()
    ctx.remember_claim(claim)
    ctx.db.add(ClaimStatusEvent(claim_id=claim.id, from_status=None, to_status=status, reason="Claim imported", batch_id=ctx.batch.id))

    # Payments and notes that arrived before their claim attach now.
    attached = 0
    for model in (Payment, Activity):
        attached += (
            ctx.db.query(model)
            .filter_by(account_id=claim.account_id, claim_number=claim.claim_number, claim_id=None)
            .update({model.claim_id: claim.id})
        )
    if attached:
        warn(f"{label}: attached {attached} earlier payment(s) or note(s) that were waiting for this claim")
    return claim


def _apply_newer_version(ctx: ImportContext, claim: Claim, parsed: ClaimRow, payers, created_at, future, warn) -> None:
    label = f"{claim.account_id}/{claim.claim_number}"
    # A blank cell in a newer version never erases a value we already have.
    kept = [
        column
        for column in ("patient_ref", "payer_name", "date_of_service", "billed_amount", "expected_amount",
                       "denial_date", "denial_received_date", "denial_reason")
        if getattr(parsed, column) is None and _current_value(claim, column) is not None
    ]
    if kept:
        warn(f"{label}: newer version has blank {', '.join(kept)}; kept the values we had")
    _set_hospital_fields(claim, parsed, payers, created_at)
    _update_data_issues(claim, future, warn)

    # Status may only move forward, and never out of a final denial or to Paid.
    incoming = parsed.status
    if (
        incoming in rules.STATUSES
        and claim.status != rules.DENIED_FINAL
        and rules.STATUS_ORDER[incoming] > rules.STATUS_ORDER[claim.status]
    ):
        ctx.db.add(
            ClaimStatusEvent(
                claim_id=claim.id, from_status=claim.status, to_status=incoming,
                reason="Hospital file", batch_id=ctx.batch.id,
            )
        )
        claim.status = incoming


def _current_value(claim: Claim, column: str):
    if column == "payer_name":
        return claim.payer_id
    return getattr(claim, column)


def _set_hospital_fields(claim: Claim, parsed: ClaimRow, payers: "PayerDirectory", created_at: datetime) -> None:
    """Copy the hospital's fields onto the claim, skipping blanks (see _apply_newer_version)."""
    if parsed.patient_ref is not None:
        claim.patient_ref = parsed.patient_ref
    if parsed.payer_name is not None:
        claim.payer = payers.get_or_create(parsed.payer_name)
    for column in ("date_of_service", "billed_amount", "expected_amount", "denial_date",
                   "denial_received_date", "denial_reason"):
        value = getattr(parsed, column)
        if value is not None:
            setattr(claim, column, value)
    if parsed.status is not None:
        claim.file_status = parsed.status
    claim.appeal_deadline, claim.deadline_estimated = rules.appeal_deadline(claim.denial_received_date, claim.denial_date)
    claim.version_created_at = created_at


def _update_data_issues(claim: Claim, future_timestamp: bool, warn) -> None:
    issues = _data_issues(claim, future_timestamp)
    for issue in issues:
        # The future timestamp was already reported with its own message.
        if issue not in (claim.data_issues or []) and issue != ISSUE_FUTURE_TIMESTAMP:
            warn(f"{claim.account_id}/{claim.claim_number}: {issue}")
    claim.data_issues = issues


def _data_issues(claim: Claim, future_timestamp: bool) -> list[str]:
    issues = []
    if claim.date_of_service and claim.denial_date and claim.denial_date < claim.date_of_service:
        issues.append(ISSUE_DATES_CONFLICT)
    if claim.appeal_deadline is None:
        issues.append(ISSUE_NO_DEADLINE)
    elif claim.deadline_estimated:
        issues.append(ISSUE_DEADLINE_ESTIMATED)
    if claim.payer is None:
        issues.append(ISSUE_NO_PAYER)
    if future_timestamp:
        issues.append(ISSUE_FUTURE_TIMESTAMP)
    return issues


class PayerDirectory:
    """Finds payers by normalized name. 'Pioneer Mutual Health  ' and 'PIONEER MUTUAL HEALTH' are one payer.

    Deliberately no fuzzy matching: merging two different payers would quietly corrupt the
    dashboard, while a duplicate is visible and easy to fix.
    """

    def __init__(self, ctx: ImportContext):
        self.db = ctx.db
        self.by_key = {p.match_key: p for p in ctx.db.query(Payer)}

    def get_or_create(self, name: str) -> Payer:
        key = payer_match_key(name)
        payer = self.by_key.get(key)
        if payer is None:
            payer = Payer(name=name, match_key=key)
            self.db.add(payer)
            self.db.flush()
            self.by_key[key] = payer
        elif payer.name.isupper() and not name.isupper():
            payer.name = name  # prefer "Summit Benefits Group" over "SUMMIT BENEFITS GROUP" for display
        return payer
