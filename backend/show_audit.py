"""Show who viewed or changed claims. For admins, run from the backend folder.

    python show_audit.py                      # the last 7 days
    python show_audit.py --claim H04/7738390  # everyone who opened or changed one claim
    python show_audit.py --user analyst --days 30

Times are Central. The request ID finds the matching lines in the app's logs.
"""

import argparse
from datetime import UTC, timedelta

from app.database import SessionLocal
from app.migrate import upgrade_database
from app.models import AuditLog, Claim, User
from app.services.clock import CENTRAL, now_utc

upgrade_database()

parser = argparse.ArgumentParser(description="Show the audit log")
parser.add_argument("--claim", help="claim as HOSPITAL/NUMBER, e.g. H04/7738390")
parser.add_argument("--user", help="username")
parser.add_argument("--days", type=int, default=7, help="how far back to look (default 7)")
parser.add_argument("--limit", type=int, default=500)
args = parser.parse_args()

db = SessionLocal()
try:
    query = (
        db.query(AuditLog, User.username, Claim.account_id, Claim.claim_number)
        .outerjoin(User, User.id == AuditLog.user_id)
        .outerjoin(Claim, Claim.id == AuditLog.claim_id)
        .filter(AuditLog.created_at >= now_utc() - timedelta(days=args.days))
    )
    if args.claim:
        hospital, _, number = args.claim.strip().upper().partition("/")
        claim = db.query(Claim).filter_by(account_id=hospital, claim_number=number.lstrip("0") or number).first()
        if claim is None:
            raise SystemExit(f"No claim {args.claim}")
        query = query.filter(AuditLog.claim_id == claim.id)
    if args.user:
        user = db.query(User).filter_by(username=args.user.lower().strip()).first()
        if user is None:
            raise SystemExit(f"No user {args.user}")
        query = query.filter(AuditLog.user_id == user.id)

    rows = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(args.limit).all()
    print(f"{'When (Central)':<20} {'User':<14} {'Action':<32} {'Claim':<14} Request ID")
    for entry, username, hospital, number in rows:
        when = entry.created_at.replace(tzinfo=UTC).astimezone(CENTRAL)
        claim_text = f"{hospital}/{number}" if hospital else "-"
        print(f"{when:%Y-%m-%d %H:%M:%S}  {username or '-':<14} {entry.action:<32} {claim_text:<14} {entry.request_id or '-'}")
    if not rows:
        print("Nothing in this period.")
finally:
    db.close()
