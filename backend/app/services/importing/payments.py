"""payments.csv: money received from payers.

Rules (DECISIONS.md, "payments.csv"):
- A payment is unique by hospital and reference. A repeat is skipped; the same reference
  with different details is refused and reported. Money is never overwritten silently.
- Payments are never deduplicated by amount or date: two equal amounts can be installments.
  The exception is a row with no reference, which can only be matched on its details.
- A payment for a claim we don't have is kept as unmatched and attaches when the claim arrives.
- Money on a closed claim counts as recovered; the claim stays closed and is flagged.
"""

from ...models import Payment
from .. import rules
from .context import ImportContext
from .parsing import RowError, normalize_claim_number, normalize_reference, parse_date, parse_money, required


def import_payments(ctx: ImportContext, rows) -> None:
    for row_number, row in rows:
        warn = lambda message, n=row_number: ctx.report.warn(n, message)  # noqa: E731
        try:
            if "__error__" in row:
                raise RowError(row["__error__"])
            account_id = required(row, "account_id").upper()
            claim_number = normalize_claim_number(row.get("claim_number"))
            payment_date = parse_date(row.get("payment_date"), "payment_date")
            amount = parse_money(row.get("amount"), "amount")
            if payment_date is None:
                raise RowError("payment_date is blank")
            if amount is None:
                raise RowError("amount is blank")
            if not ctx.hospital_exists(account_id):
                raise RowError(f"Unknown hospital {account_id}; import the hospitals file (accounts.csv) first")
        except RowError as e:
            ctx.report.error(row_number, e.message)
            continue

        label = f"{account_id}/{claim_number}"
        reference = normalize_reference(row.get("reference"))

        if reference:
            existing = ctx.db.query(Payment).filter_by(account_id=account_id, reference=reference).first()
            if existing is not None:
                if (existing.claim_number, existing.payment_date, existing.amount) == (claim_number, payment_date, amount):
                    ctx.report.counts["duplicates"] += 1
                else:
                    ctx.report.error(
                        row_number,
                        f"Payment {reference} is already recorded with a different claim, date or amount; "
                        "not changed. Check with the hospital which one is right.",
                    )
                continue
        else:
            # Without a reference the only identity is the payment's details.
            existing = (
                ctx.db.query(Payment)
                .filter_by(account_id=account_id, claim_number=claim_number, payment_date=payment_date,
                           amount=amount, reference=None)
                .first()
            )
            if existing is not None:
                ctx.report.counts["duplicates"] += 1
                warn(f"{label}: payment has no reference and matches one already recorded; skipped")
                continue
            warn(f"{label}: payment has no reference; matched on hospital, claim, date and amount")

        claim = ctx.find_claim(account_id, claim_number)
        if claim is None:
            ctx.report.counts["unmatched"] += 1
            warn(f"No claim {label} yet. Payment kept as unmatched; it will attach when the claim arrives")
        elif claim.status == rules.DENIED_FINAL:
            warn(f"{label} is Denied - Final but received a payment. It counts as recovered; review the claim")
        if amount < 0:
            warn(f"{label}: negative amount recorded as a reversal")
        if payment_date > ctx.today:
            warn(f"{label}: payment_date {payment_date.isoformat()} is in the future")

        ctx.db.add(
            Payment(
                account_id=account_id,
                claim_number=claim_number,
                claim_id=claim.id if claim else None,
                payment_date=payment_date,
                amount=amount,
                reference=reference,
                batch_id=ctx.batch.id,
            )
        )
        ctx.db.flush()
        ctx.report.counts["created"] += 1
