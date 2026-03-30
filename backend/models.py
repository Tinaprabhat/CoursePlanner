"""backend/models.py — Pydantic schemas."""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class RegisterRequest(BaseModel):
    username: str
    email:    str
    password: str

class QueryRequest(BaseModel):
    query:             str
    mode:              str            # "upload" or "general"
    session_id:        Optional[str]  = None
    program:           Optional[str]  = None
    batch_year:        Optional[str]  = None
    semester:          Optional[str]  = None
    max_credits:       Optional[int]  = None
    completed_courses: Optional[str]  = None
    selected_minor:    Optional[str]  = None

class QueryResponse(BaseModel):
    session_id: str
    status:     str
    result:     Optional[str] = None
    mode_used:  str

class DocInfo(BaseModel):
    doc_id:      str
    filename:    str
    indexed:     bool
    uploaded_at: datetime

class IndexStatusResponse(BaseModel):
    indexed:     bool
    doc_count:   int
    chunk_count: int
    docs:        List[DocInfo]