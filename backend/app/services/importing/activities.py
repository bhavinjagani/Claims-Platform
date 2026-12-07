"""activities.csv: calls and notes logged by analysts in the hospital's system.

Rules (DECISIONS.md, "activities.csv"):
- An activity is identified by hospital, claim, date, author and text, so re-importing adds nothing.
- The type is imported as recorded, even when the text suggests otherwise; analysts can correct it.
- Authors are stored as text and marked as imported; they don't become logins.
- Notes never create payments or change a claim.
"""

from ...models import Activity
from .context import ImportContext
from .parsing import RowError, clean, collapse_spaces, fingerprint, normalize_claim_number, parse_date, required

ACTIVITY_TYPES = {"call": "Call", "email": "Email", "e-mail": "Email", "chat": "Chat", "note": "Note"}


def activity_fingerprint(account_id: str, claim_number: str, activity_date, author: str, text: str) -> str:
    return fingerprint(account_id, claim_number, activity_date.isoformat(), author, text)


def import_activities(ctx: ImportContext, rows) -> None:
    for row_number, row in rows:
        warn = lambda message, n=row_number: ctx.report.warn(n, message)  # noqa: E731
        try:
            if "__error__" in row:
                raise RowError(row["__error__"])
            account_id = required(row, "account_id").upper()
            claim_number = normalize_claim_number(row.get("claim_number"))
            activity_date = parse_date(row.get("activity_date"), "activity_date")
            if activity_date is None:
                raise RowError("activity_date is blank")
            text = clean(row.get("note"))
            if not text:
                raise RowError("note is blank")
            if not ctx.hospital_exists(account_id):
                raise RowError(f"Unknown hospital {account_id}; import the hospitals file (accounts.csv) first")
        except RowError as e:
            ctx.report.error(row_number, e.message)
            continue

        label = f"{account_id}/{claim_number}"
        author = collapse_spaces(row.get("author")) or "Unknown"
        raw_type = collapse_spaces(row.get("type"))
        activity_type = ACTIVITY_TYPES.get(raw_type.lower())
        if activity_type is None:
            activity_type = raw_type.title() or "Note"
            warn(f"{label}: activity type '{raw_type}' is not Call, Email, Chat or Note; saved as '{activity_type}'")

        key = activity_fingerprint(account_id, claim_number, activity_date, author, text)
        if ctx.db.query(Activity.id).filter_by(fingerprint=key).first():
            ctx.report.counts["duplicates"] += 1
            continue

        claim = ctx.find_claim(account_id, claim_number)
        if claim is None:
            ctx.report.counts["unmatched"] += 1
            warn(f"No claim {label} yet. Activity kept; it will attach when the claim arrives")

        ctx.db.add(
            Activity(
                account_id=account_id,
                claim_number=claim_number,
                claim_id=claim.id if claim else None,
                activity_date=activity_date,
                type=activity_type,
                author=author,
                text=text,
                source="import",
                batch_id=ctx.batch.id,
                fingerprint=key,
            )
        )
        ctx.db.flush()
        ctx.report.counts["created"] += 1
