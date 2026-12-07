from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class ActivityCreate(BaseModel):
    type: str
    activity_date: date
    text: str = Field(max_length=5000)
    next_follow_up: date | None = None  # also set the claim's next follow-up


class ActivityUpdate(BaseModel):
    type: str
    activity_date: date
    text: str = Field(max_length=5000)
    # The revision the analyst edited. If someone corrected the entry since, the request gets 409.
    expected_revision: int


class ActivityVersionOut(BaseModel):
    revision: int
    type: str
    activity_date: date
    text: str
    written_by: str
    written_at: datetime
    replaced_by: str
    replaced_at: datetime


class ActivityOut(BaseModel):
    id: int
    type: str
    activity_date: date
    text: str
    author: str
    imported: bool
    created_at: datetime
    revision: int
    edited_at: datetime | None
    edited_by: str | None
    follow_up_set_to: date | None
    can_edit: bool
    earlier_versions: list[ActivityVersionOut]  # newest first; the original is last


class StatusChange(BaseModel):
    status: str
    reason: str | None = Field(default=None, max_length=2000)
    appeal_filed_on: date | None = None  # required when moving to Appealed
    next_follow_up: date | None = None  # optional: when to check on the claim next
    # The status the analyst saw. If someone changed it since, the request is refused with 409.
    expected_status: str | None = None


class StatusEventOut(BaseModel):
    id: int
    from_status: str | None
    to_status: str
    reason: str | None
    appeal_filed_on: date | None
    changed_by: str  # an analyst's name, or the file that changed it
    changed_at: datetime


class StatusChangeResult(BaseModel):
    summary: "ClaimSummary"
    warnings: list[str]


class ClaimSummary(BaseModel):
    """A claim as lists show it. Money is sent as strings ("6588.13") so no cents are lost."""

    id: int
    account_id: str
    hospital_name: str | None
    claim_number: str
    payer_name: str | None
    status: str
    payment_state: str  # Unpaid, Partially paid, Paid in full
    expected_amount: Decimal
    received_amount: Decimal
    balance: Decimal
    appeal_deadline: date | None
    deadline_estimated: bool
    days_left: int | None
    next_follow_up: date | None
    issues: list[str]
    reason: str | None = None  # why it's on today's worklist


class WorklistGroup(BaseModel):
    key: str
    title: str
    description: str
    claims: list[ClaimSummary]


class WorklistOut(BaseModel):
    today: date
    groups: list[WorklistGroup]
    waiting_count: int  # filed claims whose follow-up is in the future


class ImportMessage(BaseModel):
    row: int | None
    message: str


class ImportFileReport(BaseModel):
    filename: str
    kind: str | None
    batch_id: int | None
    counts: dict[str, int]
    errors: list[ImportMessage]
    warnings: list[ImportMessage]
    error_count: int
    warning_count: int
    failed: bool

    model_config = {"from_attributes": True}


class ImportResult(BaseModel):
    files: list[ImportFileReport]


class ImportBatchOut(BaseModel):
    id: int
    kind: str
    filename: str
    imported_at: datetime
    imported_by: str | None
    row_count: int
    summary: dict[str, int]


StatusChangeResult.model_rebuild()


class MonthTotal(BaseModel):
    month: str  # "2026-11"
    recovered: Decimal
    payments: int


class MonthRow(MonthTotal):
    unmatched: Decimal


class HospitalRecovery(BaseModel):
    account_id: str
    name: str
    recovered: Decimal
    unmatched: Decimal  # payments for claims we don't have yet
    still_owed: Decimal  # balance on open claims


class PayerRecovery(BaseModel):
    payer_id: int | None  # None: claims sent without a payer
    name: str
    recovered: Decimal
    still_owed: Decimal


class DashboardOut(BaseModel):
    today: date
    this_month: MonthTotal
    last_month: MonthTotal
    total_recovered: Decimal
    unmatched_total: Decimal
    unmatched_count: int
    deposits_total: Decimal  # total_recovered + unmatched_total: what reached the bank
    still_owed: Decimal
    by_month: list[MonthRow]  # last 12 months, oldest first, empty months included
    by_hospital: list[HospitalRecovery]  # every hospital, largest recovered first
    by_payer: list[PayerRecovery]  # every payer, largest recovered first


class AiTextOut(BaseModel):
    """An AI-written summary. `text` is None until someone asks for one."""

    text: str | None = None
    warnings: list[str] = []  # problems the app found by checking the text against the records
    model: str | None = None
    generated_at: datetime | None = None
    stale: bool = False  # the records changed after this text was written
