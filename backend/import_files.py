"""Import hospital CSV files from the command line, using the same rules as the app.

    python import_files.py ../data/*.csv
    python import_files.py weekly/claims.csv --user analyst
"""

import argparse
import logging
from pathlib import Path

from app.database import SessionLocal
from app.migrate import upgrade_database
from app.models import User
from app.services.importing import UploadedFile, import_files

parser = argparse.ArgumentParser(description="Import hospital CSV files (hospitals, claims, payments, activities)")
parser.add_argument("paths", nargs="+", type=Path)
parser.add_argument("--user", help="username to record as the importer (default: recorded as command line)")
args = parser.parse_args()

logging.basicConfig(level=logging.WARNING)
upgrade_database()
db = SessionLocal()
try:
    user = None
    if args.user:
        user = db.query(User).filter_by(username=args.user.strip().lower()).first()
        if user is None:
            raise SystemExit(f"No user named {args.user!r}. Create one with create_admin.py first.")

    files = [UploadedFile(filename=p.name, content=p.read_bytes()) for p in args.paths]
    for report in import_files(db, files, user):
        counts = ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in report.counts.items() if n) or "nothing new"
        print(f"{report.filename} ({report.kind or 'not imported'}): {counts}")
        for m in report.errors:
            print(f"  ERROR   {'row ' + str(m.row) if m.row else 'file'}: {m.message}")
        for m in report.warnings:
            print(f"  warning {'row ' + str(m.row) if m.row else 'file'}: {m.message}")
finally:
    db.close()
