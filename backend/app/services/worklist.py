"""Which claims to work today, and in what order. See DECISIONS.md, "Today's worklist".

Open claims are those that are neither Denied - Final nor paid in full. They fall into:

1. Needs attention: not appealed, and the deadline has passed or can't be worked out.
2. Not yet appealed: soonest deadline first, then largest balance.
3. Follow-ups due: Appealed or In Review with a follow-up due today or earlier (or none set),
   largest balance first.

Filed claims with a future follow-up are "waiting": off today's list, still under All claims.
"Paid" comes from payments only, and "days left" is calculated against today on every request.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Account, Claim, Payer, Payment
from ..schemas import ClaimSummary, WorklistGroup, WorklistOut
from . import rules

UNPAID = "Unpaid"
PARTIALLY_PAID = "Partially paid"
PAID_IN_FULL = "Paid in full"

ATTENTION = "attention"
NOT_APPEALED = "not_appealed"
FOLLOW_UP = "follow_up"
WAITING = "waiting"
PAID = "paid"
CLOSED = "closed"

GROUPS = [
    (ATTENTION, "Needs attention", "Not appealed, and the deadline has passed or can't be worked out."),
    (NOT_APPEALED, "Not yet appealed", "Soonest deadline first. Same deadline: largest balance first."),
    (FOLLOW_UP, "Follow-ups due", "Appealed or in review, with a follow-up due today or earlier. Largest balance first."),
]


@dataclass
class ClaimState:
    """A claim with everything calculated from its payments and today's date."""

    claim: Claim
    hospital_name: str | None
    payer_name: str | None
    received: Decimal
    today: date
    issues: list[str] = field(default_factory=list)

    @property
    def balance(self) -> Decimal:
        return max(self.claim.expected_amount - self.received, Decimal("0"))

    @property
    def payment_state(self) -> str:
        if self.received >= self.claim.expected_amount:
            return PAID_IN_FULL
        return PARTIALLY_PAID if self.received > 0 else UNPAID

    @property
    def days_left(self) -> int | None:
        """Days until the appeal deadline; negative once it has passed. The deadline day itself counts."""
        deadline = self.claim.appeal_deadline
        return (deadline - self.today).days if deadline else None

    @property
    def group(self) -> str:
        claim = self.claim
        if claim.status == rules.DENIED_FINAL:
            return CLOSED
        if self.payment_state == PAID_IN_FULL:
            return PAID
        if claim.status == rules.NEW:
            if self.days_left is None or self.days_left < 0:
                return ATTENTION
            return NOT_APPEALED
        # Appealed or In Review. No follow-up date means nobody is watching it: treat as due.
        if claim.next_follow_up is None or claim.next_follow_up <= self.today:
            return FOLLOW_UP
        return WAITING

    @property
    def reason(self) -> str | None:
        """Why the claim is on today's list, in words an analyst can act on."""
        group = self.group
        if group == ATTENTION:
            if self.days_left is None:
                return "No appeal deadline can be worked out. Confirm the denial dates with the hospital."
            return f"Appeal deadline passed {_days(-self.days_left)} ago. Possibly missed: confirm with the payer before closing."
        if group == NOT_APPEALED:
            return "Appeal due today" if self.days_left == 0 else f"{_days(self.days_left)} left to appeal"
        if group == FOLLOW_UP:
            follow_up = self.claim.next_follow_up
            if follow_up is None:
                return "No follow-up date set"
            overdue = (self.today - follow_up).days
            return "Follow-up due today" if overdue == 0 else f"Follow-up {_days(overdue)} overdue"
        return None


def _days(n: int) -> str:
    return f"{n} day" if n == 1 else f"{n} days"


def sort_key(state: ClaimState):
    """Order within a group."""
    if state.group == NOT_APPEALED:
        return (state.claim.appeal_deadline, -state.balance, state.claim.id)
    return (-state.balance, state.claim.id)


def money_issues(state: ClaimState) -> list[str]:
    """Problems that depend on payments, so they're worked out on every request rather than stored."""
    claim = state.claim
    issues = []
    if claim.file_status == "Paid" and state.payment_state != PAID_IN_FULL:
        issues.append("Hospital file says Paid, but the payments received don't cover it")
    if claim.status == rules.DENIED_FINAL and state.received > 0:
        issues.append("Payment received on a Denied - Final claim: review whether to reopen")
    if state.received > claim.expected_amount:
        issues.append("Received more than expected: check for an overpayment")
    return issues


def load_states(db: Session, today: date, claim_ids: list[int] | None = None) -> list[ClaimState]:
    """Claims with their hospital, payer and amount received, in one query."""
    received = (
        db.query(Payment.claim_id, func.sum(Payment.amount).label("received"))
        .filter(Payment.claim_id.isnot(None))
        .group_by(Payment.claim_id)
        .subquery()
    )
    query = (
        db.query(Claim, Account.hospital_name, Payer.name, received.c.received)
        .outerjoin(Account, Account.account_id == Claim.account_id)
        .outerjoin(Payer, Payer.id == Claim.payer_id)
        .outerjoin(received, received.c.claim_id == Claim.id)
    )
    if claim_ids is not None:
        query = query.filter(Claim.id.in_(claim_ids))

    states = []
    for claim, hospital_name, payer_name, amount in query:
        state = ClaimState(
            claim=claim,
            hospital_name=hospital_name,
            payer_name=payer_name,
            received=Decimal(str(amount or 0)).quantize(Decimal("0.01")),
            today=today,
        )
        state.issues = list(claim.data_issues or []) + money_issues(state)
        states.append(state)
    return states


@dataclass
class Worklist:
    today: date
    groups: dict[str, list[ClaimState]]
    waiting_count: int


def build_worklist(db: Session, today: date) -> Worklist:
    groups: dict[str, list[ClaimState]] = {key: [] for key, _, _ in GROUPS}
    waiting = 0
    for state in load_states(db, today):
        if state.group in groups:
            groups[state.group].append(state)
        elif state.group == WAITING:
            waiting += 1
    for states in groups.values():
        states.sort(key=sort_key)
    return Worklist(today=today, groups=groups, waiting_count=waiting)


def to_summary(state: ClaimState) -> ClaimSummary:
    claim = state.claim
    return ClaimSummary(
        id=claim.id,
        account_id=claim.account_id,
        hospital_name=state.hospital_name,
        claim_number=claim.claim_number,
        payer_name=state.payer_name,
        status=claim.status,
        payment_state=state.payment_state,
        expected_amount=claim.expected_amount,
        received_amount=state.received,
        balance=state.balance,
        appeal_deadline=claim.appeal_deadline,
        deadline_estimated=claim.deadline_estimated,
        days_left=state.days_left,
        next_follow_up=claim.next_follow_up,
        issues=state.issues,
        reason=state.reason,
    )


def to_worklist_out(worklist: Worklist) -> WorklistOut:
    return WorklistOut(
        today=worklist.today,
        groups=[
            WorklistGroup(key=key, title=title, description=description,
                          claims=[to_summary(s) for s in worklist.groups[key]])
            for key, title, description in GROUPS
        ],
        waiting_count=worklist.waiting_count,
    )
