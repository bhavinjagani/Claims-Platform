from fastapi import APIRouter, HTTPException, UploadFile

from ...models import ImportBatch, User
from ...schemas import ImportBatchOut, ImportFileReport, ImportResult
from ...services import audit
from ...services.importing import UploadedFile, import_files
from ..deps import CurrentUser, DbSession

router = APIRouter(prefix="/imports", tags=["import"])

MAX_FILES = 20
MAX_FILE_BYTES = 10 * 1024 * 1024  # a weekly hospital file is a few hundred KB


@router.post("", response_model=ImportResult)
def upload_files(files: list[UploadFile], db: DbSession, user: CurrentUser):
    """Import one or more hospital CSV files. The kind of each file is read from its headers."""
    if not files:
        raise HTTPException(status_code=400, detail="Choose at least one file to import")
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"Import at most {MAX_FILES} files at a time")

    uploads = []
    for file in files:
        content = file.file.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail=f"{file.filename} is larger than 10 MB")
        uploads.append(UploadedFile(filename=file.filename or "upload.csv", content=content))

    reports = import_files(db, uploads, user)
    # Which claims each file touched is in its import batch; the audit row records who and when.
    audit.record(db, audit.FILES_IMPORTED, user)
    db.commit()
    return ImportResult(files=[ImportFileReport.model_validate(r) for r in reports])


@router.get("", response_model=list[ImportBatchOut])
def import_history(db: DbSession, limit: int = 50):
    """Recent imports: who imported which file, when, and what happened."""
    rows = (
        db.query(ImportBatch, User.display_name)
        .outerjoin(User, User.id == ImportBatch.imported_by_id)
        .order_by(ImportBatch.imported_at.desc(), ImportBatch.id.desc())
        .limit(min(limit, 200))
        .all()
    )
    return [
        ImportBatchOut(
            id=batch.id,
            kind=batch.kind,
            filename=batch.filename,
            imported_at=batch.imported_at,
            imported_by=name or "Command line",
            row_count=batch.row_count,
            summary=batch.summary or {},
        )
        for batch, name in rows
    ]
