"""A few sentences explaining the recovery dashboard: how the month is going, and where the money is.

The model gets the same totals the dashboard shows, plus the comparisons already worked out
(this month against last, the largest amounts still owed), so it never does arithmetic.
"""

import calendar
from datetime import date

from sqlalchemy.orm import Session

from ...models import User
from ...schemas import AiTextOut
from ..dashboard import recovery_dashboard
from . import checks
from .format import money, month
from .store import saved_or_written

SYSTEM = """You write a short narrative for a dashboard of money recovered from insurance payers. The readers are analysts and their managers, busy and not technical.

Rules:
- Use only the figures you are given, exactly as written. Don't calculate new numbers such as percentages, averages or differences.
- Remember that the current month is not over: compare it with last month carefully.
- Write 3 to 5 short sentences of plain text: how this month compares with last month, which hospitals and payers brought in the most, where the most money is still owed, and anything that needs attention, such as payments not matched to a claim or reversals. No headings, lists or markdown."""

MONTHS = 12
TOP = 5  # hospitals and payers named in the prompt; the dashboard lists them all


def dashboard_narrative(db: Session, today: date, user: User, write: bool) -> AiTextOut:
    prompt = dashboard_facts(recovery_dashboard(db, today, months=MONTHS), today)
    return saved_or_written(db, "dashboard", SYSTEM, prompt,
                            lambda answer: checks.unsupported_amounts(answer, prompt), user, write)


def dashboard_facts(data: dict, today: date) -> str:
    this, last = data["this_month"], data["last_month"]
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    difference = this["recovered"] - last["recovered"]
    lines = [
        f"Today: {today:%B} {today.day}, {today.year} (day {today.day} of {days_in_month} of this month)",
        f"Recovered this month so far ({month(this['month'])}): {money(this['recovered'])} from {this['payments']} payments",
        f"Recovered last month ({month(last['month'])}): {money(last['recovered'])} from {last['payments']} payments",
        f"This month so far is {money(abs(difference))} {'more' if difference >= 0 else 'less'} than last month",
        f"Recovered in total (payments matched to a claim): {money(data['total_recovered'])}",
        f"Payments received but not yet matched to a claim: {money(data['unmatched_total'])} ({data['unmatched_count']} payments)",
        f"Still owed on open claims: {money(data['still_owed'])}",
        f"Recovered by month, last {MONTHS} months:",
    ]
    lines += [f"- {month(m['month'])}: {money(m['recovered'])}" for m in data["by_month"]]
    if any(m["recovered"] < 0 for m in data["by_month"]):
        lines.append("A negative month means reversals were larger than payments that month.")

    for title, rows in (("hospital", data["by_hospital"]), ("payer", data["by_payer"])):
        lines.append(f"Most recovered by {title}:")
        lines += [f"- {r['name']}: {money(r['recovered'])}" for r in rows[:TOP] if r["recovered"]]
        lines.append(f"Most still owed by {title}:")
        owed = sorted(rows, key=lambda r: -r["still_owed"])[:TOP]
        lines += [f"- {r['name']}: {money(r['still_owed'])}" for r in owed if r["still_owed"]]
    return "\n".join(lines)
