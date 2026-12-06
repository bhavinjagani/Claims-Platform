from datetime import date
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


class ClaimOut(BaseModel):
    id: int
    account_id: str
    claim_number: str
    patient_ref: str
    hospital_name: str | None = None
    payer_name: str | None = None
    billed_amount: Decimal
    expected_amount: Decimal
    received_amount: Decimal = Decimal("0")
    balance: Decimal = Decimal("0")
    status: str
    appeal_deadline: date | None = None
    deadline_estimated: bool = False
    next_follow_up: date | None = None
    date_flags: str | None = None

    model_config = {"from_attributes": True}
