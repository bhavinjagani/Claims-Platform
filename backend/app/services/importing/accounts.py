"""accounts.csv: the hospitals we work for."""

from ...models import Account
from .context import ImportContext
from .parsing import RowError, clean, collapse_spaces, required


def import_accounts(ctx: ImportContext, rows) -> None:
    for row_number, row in rows:
        try:
            account_id = required(row, "account_id").upper()
            name = collapse_spaces(required(row, "hospital_name"))
        except RowError as e:
            ctx.report.error(row_number, e.message)
            continue

        city = collapse_spaces(row.get("city")) or None
        state = clean(row.get("state")).upper() or None
        if state and len(state) != 2:
            ctx.report.warn(row_number, f"{account_id}: state '{state}' isn't a two-letter code; left blank")
            state = None

        account = ctx.db.query(Account).filter_by(account_id=account_id).first()
        if account is None:
            ctx.db.add(Account(account_id=account_id, hospital_name=name, city=city, state=state))
            ctx.db.flush()
            ctx.report.counts["created"] += 1
        elif (account.hospital_name, account.city, account.state) != (name, city or account.city, state or account.state):
            account.hospital_name = name
            account.city = city or account.city
            account.state = state or account.state
            ctx.report.counts["updated"] += 1
        else:
            ctx.report.counts["unchanged"] += 1
