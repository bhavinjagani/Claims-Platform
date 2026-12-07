from datetime import UTC, date, datetime
from decimal import Decimal
from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Current time as naive UTC. SQLite drops time zones, so every stored datetime is naive UTC."""
    return datetime.now(UTC).replace(tzinfo=None)


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    hospital_name: Mapped[str] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(2), nullable=True)


class Payer(Base):
    __tablename__ = "payers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    # Name trimmed, spaces collapsed, lowercased: "Pioneer Mutual Health  " and
    # "PIONEER MUTUAL HEALTH" are the same payer. Deliberately no fuzzy matching.
    match_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(default=True)


class ImportBatch(Base):
    """One uploaded file: who imported it, when, and what happened."""

    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    imported_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)  # counts only, never row data


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (UniqueConstraint("account_id", "claim_number", name="uq_claim_hospital_number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), index=True)
    # Normalized: trimmed, uppercased, leading zeros removed. The raw spelling is kept on each ClaimVersion.
    claim_number: Mapped[str] = mapped_column(String(32), index=True)
    patient_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payer_id: Mapped[int | None] = mapped_column(ForeignKey("payers.id"), nullable=True)
    date_of_service: Mapped[date | None] = mapped_column(Date, nullable=True)
    billed_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    expected_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    denial_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Only plausible dates are stored here; placeholders like 1900-01-01 are treated as missing.
    denial_received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    appeal_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    deadline_estimated: Mapped[bool] = mapped_column(default=False)
    denial_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="New")
    # What the hospital's latest file says, for comparison. Never drives our status.
    file_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    next_follow_up: Mapped[date | None] = mapped_column(Date, nullable=True)
    # When the appeal was filed, as entered by the analyst who marked it Appealed.
    appeal_filed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # created_at of the version currently applied (naive UTC), used to decide if a new row is newer.
    version_created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Problems found in the hospital's data, e.g. "Dates conflict — confirm with hospital".
    data_issues: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    payer: Mapped[Payer | None] = relationship()


class ClaimVersion(Base):
    """Every claims-file row we received for a claim, exactly as sent. Older versions are history."""

    __tablename__ = "claim_versions"
    __table_args__ = (UniqueConstraint("claim_id", "fingerprint", name="uq_claim_version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("import_batches.id"))
    row_number: Mapped[int] = mapped_column(Integer)
    raw: Mapped[dict] = mapped_column(JSON)
    fingerprint: Mapped[str] = mapped_column(String(64))  # hash of `raw`; the same row twice is one version
    source_created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # as sent, naive UTC
    effective_created_at: Mapped[datetime] = mapped_column(DateTime)  # future timestamps capped at import time
    applied: Mapped[bool] = mapped_column(default=False)  # did this version update the claim when it arrived?
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ClaimStatusEvent(Base):
    """Every status change: who or which import, when, from, to and why."""

    __tablename__ = "claim_status_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    appeal_filed_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # set when moved to Appealed
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("account_id", "reference", name="uq_payment_hospital_reference"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), index=True)
    claim_number: Mapped[str] = mapped_column(String(32), index=True)  # normalized, kept so unmatched payments can attach later
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id"), nullable=True, index=True)  # None = unmatched
    payment_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # negative = reversal
    reference: Mapped[str | None] = mapped_column(String(64), nullable=True)  # trimmed, uppercased
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)


class Activity(Base):
    __tablename__ = "activities"
    __table_args__ = (UniqueConstraint("fingerprint", name="uq_activity_fingerprint"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), index=True)
    claim_number: Mapped[str] = mapped_column(String(32), index=True)
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id"), nullable=True, index=True)
    activity_date: Mapped[date] = mapped_column(Date)
    type: Mapped[str] = mapped_column(String(32))
    author: Mapped[str] = mapped_column(String(200))  # imported entries: the name in the file; app entries: the user's name
    text: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(16), default="app")  # "import" or "app"
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    # Hash of hospital, claim, date, author and text: an activity's identity, so re-imports add nothing.
    # Taken from the entry as imported and never changed by corrections, so a re-import still matches it.
    fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # Corrections: each edit bumps the revision and keeps the previous version in ActivityRevision.
    revision: Mapped[int] = mapped_column(Integer, default=1)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    edited_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    # If logging this entry also set the claim's next follow-up, the date it was set to.
    follow_up_set_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class ActivityRevision(Base):
    """An earlier version of a work entry, kept when someone corrects it. Nothing is deleted."""

    __tablename__ = "activity_revisions"
    __table_args__ = (UniqueConstraint("activity_id", "revision", name="uq_activity_revision"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(32))
    activity_date: Mapped[date] = mapped_column(Date)
    text: Mapped[str] = mapped_column(Text)
    written_by: Mapped[str] = mapped_column(String(200))  # who wrote this version
    written_at: Mapped[datetime] = mapped_column(DateTime)
    replaced_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    replaced_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AiText(Base):
    """The latest AI-written text for one subject (a claim, or the dashboard), kept so it isn't rewritten on every view.

    `input_hash` covers the model name and the exact prompt: when the claim or the money changes,
    the hash no longer matches and the text is shown as out of date.
    """

    __tablename__ = "ai_texts"
    id: Mapped[int] = mapped_column(primary_key=True)
    subject: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # "claim:60", "dashboard"
    input_hash: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    model: Mapped[str] = mapped_column(String(200))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)