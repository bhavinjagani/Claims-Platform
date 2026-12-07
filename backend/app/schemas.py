from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class ActivityCreate(BaseModel):
    activity_date: date
    type: str
    text: str


class StatusChange(BaseModel):
    status: str
    reason: str | None = None
    filing_date: date | None = None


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
