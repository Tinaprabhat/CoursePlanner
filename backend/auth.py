"""
backend/auth.py — JWT authentication.
Uses bcrypt directly (bypasses passlib version conflict).
"""

import uuid, os, hashlib, hmac
from pathlib import Path
from datetime import datetime, timedelta

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
import bcrypt
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from backend.database import get_db, User

load_dotenv()

SECRET_KEY     = os.getenv("SECRET_KEY", "changeme-set-a-real-secret")
ALGORITHM      = "HS256"
TOKEN_EXPIRE_H = 24

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ── Password hashing — direct bcrypt, no passlib ─────────────
def hash_password(plain: str) -> str:
    # Truncate to 72 bytes (bcrypt hard limit) via sha256 pre-hash trick
    # sha256 gives a fixed 64-char hex string, always under 72 bytes
    pre = hashlib.sha256(plain.encode("utf-8")).hexdigest().encode("utf-8")
    return bcrypt.hashpw(pre, bcrypt.gensalt()).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    pre = hashlib.sha256(plain.encode("utf-8")).hexdigest().encode("utf-8")
    return bcrypt.checkpw(pre, hashed.encode("utf-8"))


# ── JWT ───────────────────────────────────────────────────────
def create_token(user_id: str) -> str:
    exp = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_H)
    return jwt.encode({"sub": user_id, "exp": exp},
                      SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> str:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        uid = payload.get("sub")
        if not uid:
            raise HTTPException(status_code=401, detail="Invalid token")
        return uid
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ── FastAPI dependency ────────────────────────────────────────
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    uid  = decode_token(token)
    user = db.query(User).filter(User.user_id == uid).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


# ── Register / Login ─────────────────────────────────────────
def register_user(username: str, email: str,
                  password: str, db: Session) -> User:
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="Username already taken")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    base = Path(__file__).resolve().parent.parent
    uid  = str(uuid.uuid4())
    (base / "data" / "users" / uid / "uploads").mkdir(parents=True, exist_ok=True)
    (base / "data" / "chroma_db" / uid).mkdir(parents=True, exist_ok=True)
    user = User(user_id=uid, username=username, email=email,
                hashed_pw=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def login_user(username: str, password: str, db: Session) -> str:
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(password, user.hashed_pw):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return create_token(user.user_id)