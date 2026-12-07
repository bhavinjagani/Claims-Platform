"""Importing the files hospitals send us.

    reports = import_files(db, [UploadedFile("claims.csv", data)], user)

Files are recognized by their column headers and processed in dependency order
(hospitals, claims, payments, activities), whatever order they were given in.
Each file is one transaction: a bad row is skipped and reported, an unexpected
failure saves nothing from that file. Logs carry counts and ids, never row contents.
"""

import hashlib
import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from ...models import ImportBatch, User
from ..clock import now_utc, today_central
from .accounts import import_accounts
from .activities import import_activities
from .claims import import_claims
from .context import ImportContext
from .files import KIND_ORDER, ParsedFile, parse_csv
from .parsing import RowError
from .payments import import_payments
from .report import FileReport, RowMessage

__all__ = ["UploadedFile", "FileReport", "RowMessage", "import_files"]

logger = logging.getLogger(__name__)

IMPORTERS = {
    "accounts": import_accounts,
    "claims": import_claims,
    "payments": import_payments,
    "activities": import_activities,
}


@dataclass
class UploadedFile:
    filename: str
    content: bytes


def import_files(db: Session, files: list[UploadedFile], user: User | None, now: datetime | None = None) -> list[FileReport]:
    """Import files and return one report per file, in the order they were processed."""
    now = now or now_utc()
    ready: list[tuple[UploadedFile, ParsedFile, FileReport]] = []
    refused: list[FileReport] = []

    for upload in files:
        report = FileReport(filename=upload.filename)
        try:
            parsed = parse_csv(upload.content)
        except RowError as e:
            report.error(None, e.message)
            refused.append(report)
            continue
        report.kind = parsed.kind
        ready.append((upload, parsed, report))

    ready.sort(key=lambda item: KIND_ORDER.index(item[1].kind))
    for upload, parsed, report in ready:
        _import_one(db, upload, parsed, report, user, now)
    return [report for _, _, report in ready] + refused


def _import_one(db: Session, upload: UploadedFile, parsed: ParsedFile, report: FileReport, user: User | None, now: datetime) -> None:
    sha256 = hashlib.sha256(upload.content).hexdigest()
    previous = db.query(ImportBatch).filter_by(sha256=sha256).order_by(ImportBatch.imported_at.desc()).first()
    if previous is not None:
        report.warn(None, f"This exact file was already imported on {previous.imported_at:%Y-%m-%d}. Nothing new is expected.")
    if not parsed.decoded_as_utf8:
        report.warn(None, "The file isn't UTF-8; read it as a Windows (Excel) file. Check names with accents.")
    if parsed.extra_columns:
        report.warn(None, f"Ignored columns we don't use: {', '.join(parsed.extra_columns)}")

    batch = ImportBatch(
        kind=parsed.kind,
        filename=upload.filename[:255],
        sha256=sha256,
        imported_by_id=user.id if user else None,
        imported_at=now,
        row_count=len(parsed.rows),
    )
    try:
        db.add(batch)
        db.flush()
        ctx = ImportContext(db=db, batch=batch, report=report, now=now, today=today_central(now))
        IMPORTERS[parsed.kind](ctx, parsed.rows)
        batch.summary = {**report.counts, "errors": report.error_count, "warnings": report.warning_count}
        db.commit()
    except Exception:
        db.rollback()
        # The engine hides SQL parameters (database.py), so this traceback carries no row data.
        logger.exception("Import failed: kind=%s rows=%d user=%s", parsed.kind, len(parsed.rows), user.id if user else None)
        report.counts.clear()
        report.error(None, "The import failed unexpectedly and nothing from this file was saved. Please tell support.")
        return

    report.batch_id = batch.id
    logger.info(
        "Imported batch=%d kind=%s user=%s counts=%s",
        batch.id, parsed.kind, user.id if user else None, dict(batch.summary),
    )
