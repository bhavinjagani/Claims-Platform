from pathlib import Path

from fastapi import APIRouter

from ...services.importer import import_file
from ..deps import DbSession

router = APIRouter(prefix="/import", tags=["import"])

# Temporary: imports read the sample files from data/. To be replaced by file upload.
DATA_DIR = Path(__file__).resolve().parents[4] / "data"


@router.post("/{kind}")
def run_import(kind: str, db: DbSession):
    return import_file(db, kind, str(DATA_DIR / f"{kind}.csv"))
