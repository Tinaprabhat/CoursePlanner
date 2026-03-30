"""
backend/main.py — FastAPI backend, all API routes.

Run:  uvicorn backend.main:app --reload --port 8000
"""

import uuid, json, sys
from pathlib import Path
from datetime import datetime
from typing import List

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.database import get_db, User, UploadedDoc, ChatSession
from backend.auth     import (register_user, login_user,
                               get_current_user, create_token)
from backend.models   import (RegisterRequest, QueryRequest, QueryResponse,
                               IndexStatusResponse, DocInfo)
from backend.scraper  import download_general_catalog, is_general_catalog_ready

BASE_DIR = Path(__file__).resolve().parent.parent
ALLOWED  = {".pdf", ".html", ".htm", ".txt"}

app = FastAPI(title="Course Planning RAG Assistant",
              description="AI course planner grounded in your catalog.",
              version="1.0")

app.add_middleware(
    CORSMiddleware, allow_origins=["*"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)


# ── AUTH ─────────────────────────────────────────────────────────
@app.post("/api/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    user  = register_user(req.username, req.email, req.password, db)
    token = create_token(user.user_id)
    return {"access_token": token, "user_id": user.user_id,
            "username": user.username, "token_type": "bearer"}

@app.post("/api/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(),
          db: Session = Depends(get_db)):
    token = login_user(form.username, form.password, db)
    user  = db.query(User).filter(User.username == form.username).first()
    return {"access_token": token, "user_id": user.user_id,
            "username": user.username, "token_type": "bearer"}


# ── DOCUMENTS ────────────────────────────────────────────────────
@app.post("/api/docs/upload")
async def upload_docs(
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    upload_dir = BASE_DIR / "data" / "users" / current_user.user_id / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for file in files:
        if Path(file.filename).suffix.lower() not in ALLOWED:
            raise HTTPException(400, f"Unsupported: {file.filename}. Use PDF/HTML/TXT.")
        doc_id   = str(uuid.uuid4())
        filepath = upload_dir / f"{doc_id}_{file.filename}"
        with open(filepath, "wb") as f:
            f.write(await file.read())
        db.add(UploadedDoc(doc_id=doc_id, user_id=current_user.user_id,
                           filename=file.filename, filepath=str(filepath),
                           indexed=False))
        saved.append({"doc_id": doc_id, "filename": file.filename})
    db.commit()
    return {"uploaded": saved}


@app.post("/api/docs/build-index")
def build_index(current_user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    upload_dir = BASE_DIR / "data" / "users" / current_user.user_id / "uploads"
    chroma_dir = BASE_DIR / "data" / "chroma_db" / current_user.user_id
    if not upload_dir.exists() or not list(upload_dir.rglob("*.*")):
        raise HTTPException(400, "No files uploaded yet.")
    from ingestion.ingest import run_ingestion_for_user
    count = run_ingestion_for_user(upload_dir=upload_dir,
                                   chroma_dir=chroma_dir,
                                   user_id=current_user.user_id)
    db.query(UploadedDoc).filter(
        UploadedDoc.user_id == current_user.user_id
    ).update({"indexed": True})
    db.commit()
    return {"status": "indexed", "chunks": count}


@app.get("/api/docs/status", response_model=IndexStatusResponse)
def doc_status(current_user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    docs       = db.query(UploadedDoc).filter(
        UploadedDoc.user_id == current_user.user_id).all()
    chroma_dir = BASE_DIR / "data" / "chroma_db" / current_user.user_id
    count      = 0
    if chroma_dir.exists():
        try:
            from tools.retrieval_tool import get_vectorstore
            vs    = get_vectorstore(user_id=current_user.user_id, mode="upload")
            count = vs._collection.count()
        except Exception:
            pass
    return IndexStatusResponse(
        indexed=any(d.indexed for d in docs),
        doc_count=len(docs), chunk_count=count,
        docs=[DocInfo(doc_id=d.doc_id, filename=d.filename,
                      indexed=d.indexed, uploaded_at=d.uploaded_at)
              for d in docs],
    )


@app.delete("/api/docs/{doc_id}")
def delete_doc(doc_id: str,
               current_user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    doc = db.query(UploadedDoc).filter(
        UploadedDoc.doc_id == doc_id,
        UploadedDoc.user_id == current_user.user_id).first()
    if not doc:
        raise HTTPException(404, "Document not found")
    Path(doc.filepath).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()
    return {"deleted": doc_id}


# ── QUERY ────────────────────────────────────────────────────────
@app.post("/api/query", response_model=QueryResponse)
def run_query(req: QueryRequest,
              current_user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    session_id = req.session_id or str(uuid.uuid4())

    if req.mode == "upload":
        chroma_dir = BASE_DIR / "data" / "chroma_db" / current_user.user_id
        if not chroma_dir.exists() or not any(chroma_dir.rglob("*.sqlite3")):
            raise HTTPException(400,
                "No catalog indexed. Upload files and build index first.")

    elif req.mode == "general":
        if not is_general_catalog_ready():
            download_general_catalog()
            from ingestion.ingest import run_ingestion_for_general
            run_ingestion_for_general()
    else:
        raise HTTPException(400, "mode must be 'upload' or 'general'")

    # Build student context from form fields
    ctx = []
    if req.program:           ctx.append(f"Program/Major: {req.program}")
    if req.batch_year:        ctx.append(f"Batch Year: {req.batch_year}")
    if req.semester:          ctx.append(f"Target Semester: {req.semester}")
    if req.max_credits:       ctx.append(f"Max Credits: {req.max_credits}")
    if req.completed_courses: ctx.append(f"Completed Courses: {req.completed_courses}")
    student_context = "\n".join(ctx) if ctx else "Not provided"

    from crew.rag_chain import run_rag_chain
    result = run_rag_chain(
        query=req.query, mode=req.mode,
        user_id=current_user.user_id,
        student_context=student_context,
        selected_minor=getattr(req, "selected_minor", "") or "",
    )

    # Persist session
    session = db.query(ChatSession).filter(
        ChatSession.session_id == session_id).first()
    if not session:
        session = ChatSession(session_id=session_id,
                              user_id=current_user.user_id,
                              mode=req.mode, messages="[]")
        db.add(session)
    msgs = json.loads(session.messages)
    msgs.append({"role": "user",      "content": req.query,   "ts": str(datetime.utcnow())})
    msgs.append({"role": "assistant", "content": str(result), "ts": str(datetime.utcnow())})
    session.messages   = json.dumps(msgs)
    session.updated_at = datetime.utcnow()
    db.commit()

    return QueryResponse(session_id=session_id, status="complete",
                         result=str(result), mode_used=req.mode)


# ── SESSIONS ─────────────────────────────────────────────────────
@app.get("/api/sessions")
def list_sessions(current_user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    rows = db.query(ChatSession).filter(
        ChatSession.user_id == current_user.user_id
    ).order_by(ChatSession.updated_at.desc()).limit(20).all()
    return [{
        "session_id": s.session_id,
        "mode":       s.mode,
        "updated_at": str(s.updated_at),
        "preview":    (json.loads(s.messages)[-2]["content"][:80]
                       if len(json.loads(s.messages)) >= 2 else ""),
    } for s in rows]


@app.get("/")
def root():
    return {"status": "Course Planning RAG Assistant running",
            "docs": "http://localhost:8000/docs"}


# ── MINOR ROUTES ──────────────────────────────────────────────
from pydantic import BaseModel

class MinorRecommendRequest(BaseModel):
    major: str
    mode:  str = "general"

class MinorPlanRequest(BaseModel):
    major: str
    minor: str
    mode:  str = "general"

@app.post("/api/minor/recommend")
def minor_recommend(
    req: MinorRecommendRequest,
    current_user: User = Depends(get_current_user),
):
    """Get minor recommendations for a given major."""
    from crew.rag_chain import run_minor_recommendation
    text, minors = run_minor_recommendation(
        major=req.major,
        user_id=current_user.user_id,
        mode=req.mode,
    )
    return {"recommendations": text, "available_minors": minors}


@app.post("/api/minor/plan")
def minor_plan(
    req: MinorPlanRequest,
    current_user: User = Depends(get_current_user),
):
    """Get a detailed course plan for a selected minor."""
    from crew.rag_chain import run_minor_plan
    plan = run_minor_plan(
        major=req.major,
        minor=req.minor,
        user_id=current_user.user_id,
        mode=req.mode,
    )
    return {"plan": plan}