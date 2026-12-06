import argparse
from passlib.context import CryptContext

from app.database import SessionLocal, engine, Base
from app.models import User

Base.metadata.create_all(bind=engine)
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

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
    else:
        db.add(User(username=username, display_name=args.name or args.username, password_hash=pwd_context.hash(args.password)))
    db.commit()
    print(f"Created or updated user: {username}")
finally:
    db.close()
