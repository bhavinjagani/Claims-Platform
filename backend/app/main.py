from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from passlib.context import CryptContext
from sqlalchemy import func
from sqlalchemy.orm import Session

from .auth import get_current_user
from .database import Base, engine, get_db
from .importer import import_accounts, import_activities, import_claims, import_payments
from .models import Account, Activity, Claim, Payment, Payer, User
from .schemas import ActivityCreate, LoginRequest, StatusChange

Base.metadata.create_all(bind=engine)
app = FastAPI(title="ERISA Claims Platform")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/login")
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(username=body.username.lower()).first()
    if not user or not pwd_context.verify(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    response.set_cookie("session_user", str(user.id), httponly=True, samesite="lax", max_age=8 * 60 * 60)
    return {"id": user.id, "username": user.username, "display_name": user.display_name}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie("session_user")
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "username": user.username, "display_name": user.display_name}


@app.get("/api/accounts")
def accounts(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(Account).order_by(Account.hospital_name).all()


@app.get("/api/claims")
def claims(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(Claim).order_by(Claim.appeal_deadline, Claim.expected_amount.desc()).all()


@app.get("/api/claims/{claim_id}")
def claim_detail(claim_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    claim = db.get(Claim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    received = sum((p.amount for p in db.query(Payment).filter_by(claim_id=claim.id).all()), Decimal("0"))
    hospital = db.query(Account).filter_by(account_id=claim.account_id).first()
    activities = db.query(Activity).filter_by(claim_id=claim.id).order_by(Activity.activity_date.desc()).all()
    payments = db.query(Payment).filter_by(claim_id=claim.id).order_by(Payment.payment_date.desc()).all()
    return {"claim": claim, "hospital": hospital, "payer": claim.payer, "received": received, "balance": max(claim.expected_amount - received, Decimal("0")), "activities": activities, "payments": payments}


@app.post("/api/claims/{claim_id}/activities")
def add_activity(claim_id: int, body: ActivityCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    claim = db.get(Claim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    activity = Activity(account_id=claim.account_id, claim_number=claim.claim_number, claim_id=claim.id, activity_date=body.activity_date, type=body.type, author=user.display_name, text=body.text)
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity


@app.post("/api/claims/{claim_id}/status")
def change_status(claim_id: int, body: StatusChange, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    claim = db.get(Claim, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    allowed = {"New", "Appealed", "In Review", "Denied - Final"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid status")
    if body.status == "Denied - Final" and not body.reason:
        raise HTTPException(status_code=400, detail="A reason is required to deny a claim finally")
    claim.status = body.status
    db.commit()
    return {"ok": True, "status": claim.status}


@app.post("/api/import/{kind}")
def run_import(kind: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    data_dir = Path(__file__).resolve().parents[2] / "data"
    handlers = {"accounts": import_accounts, "claims": import_claims, "payments": import_payments, "activities": import_activities}
    if kind not in handlers:
        raise HTTPException(status_code=404, detail="Unknown import type")
    return handlers[kind](db, str(data_dir / f"{kind}.csv"))


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    payments = db.query(Payment).all()
    matched = sum((p.amount for p in payments if p.claim_id), Decimal("0"))
    unmatched = sum((p.amount for p in payments if not p.claim_id), Decimal("0"))
    return {"matched_recovered": matched, "unmatched_payments": unmatched, "payment_count": len(payments)}
