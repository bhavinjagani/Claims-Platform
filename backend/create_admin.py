import argparse
from app.services.auth import pwd_context
from app.database import SessionLocal
from app.migrate import upgrade_database
from app.models import User, UserSession

upgrade_database()

parser = argparse.ArgumentParser(description="Create or reset a local analyst account")
parser.add_argument("username")
parser.add_argument("password")
parser.add_argument("--name", default=None)
args = parser.parse_args()

db = SessionLocal()
try:
    username = args.username.lower().strip()
    user = db.query(User).filter_by(username=username).first()
    if user:
        user.password_hash = pwd_context.hash(args.password)
        user.display_name = args.name or user.display_name
        user.is_active = True
        # A password reset signs the user out everywhere.
        db.query(UserSession).filter_by(user_id=user.id).delete()
    else:
        db.add(User(username=username, display_name=args.name or args.username, password_hash=pwd_context.hash(args.password)))
    db.commit()
    print(f"Created or updated user: {username}")
finally:
    db.close()
