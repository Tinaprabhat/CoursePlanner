"""
backend/database.py
SQLite database — users, uploaded documents, chat sessions.
No separate database server needed — stores to data/app.db
"""

import uuid
from pathlib import Path
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, String,
    DateTime, Boolean, Text, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH  = BASE_DIR / "data" / "app.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

engine       = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base         = declarative_base()


class User(Base):
    __tablename__ = "users"
    user_id    = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username   = Column(String, unique=True, nullable=False)
    email      = Column(String, unique=True, nullable=False)
    hashed_pw  = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    docs       = relationship("UploadedDoc", back_populates="owner")
    sessions   = relationship("ChatSession", back_populates="owner")


class UploadedDoc(Base):
    __tablename__ = "uploaded_docs"
    doc_id      = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id     = Column(String, ForeignKey("users.user_id"))
    filename    = Column(String, nullable=False)
    filepath    = Column(Text, nullable=False)
    indexed     = Column(Boolean, default=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    owner       = relationship("User", back_populates="docs")


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    session_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id    = Column(String, ForeignKey("users.user_id"))
    mode       = Column(String)           # "upload" or "general"
    messages   = Column(Text, default="[]")   # JSON list of {role, content, ts}
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    owner      = relationship("User", back_populates="sessions")


def create_tables():
    Base.metadata.create_all(bind=engine)

def get_db():
    """FastAPI dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


create_tables()
