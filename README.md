# Course Planning RAG Assistant
**Purple Merit Technologies | AI/ML Engineer Intern Assessment 1**

AI-powered academic advisor — answers course planning questions grounded in your uploaded catalog. Runs 100% locally using Ollama. No API keys, no internet needed at query time.

---

## Architecture

```
User (browser)
      │
      ▼
Streamlit UI (port 8501)
      │  HTTP
      ▼
FastAPI Backend (port 8000)
      │
      ├─── Upload mode → User's ChromaDB collection
      │                  data/chroma_db/{user_id}/
      │
      └─── General mode → MIT OCW ChromaDB collection
                          data/chroma_db/general/
                              │
                              ▼
                    LangChain RAG Chain
                    (1 call to Ollama phi4-mini)
                              │
                              ▼
                    Structured Answer
                    Decision · Plan · Citations · Gaps
```

**Stack:**
| Component | Choice | Why |
|---|---|---|
| LLM | Ollama phi4-mini | Local, free, 15-20 tok/s on CPU |
| Embeddings | all-MiniLM-L6-v2 | CPU-safe, 80MB, 384-dim |
| Vector store | ChromaDB (local) | Persistent, no cloud needed |
| Chunk size | 600 chars | Fits one complete prereq rule |
| Overlap | 100 chars | Preserves cross-boundary context |
| Retrieval | MMR top-5 | Diverse, non-redundant results |
| Backend | FastAPI + SQLite | Lightweight, no extra servers |
| Frontend | Streamlit | Simple, fast to demo |

---

## Repo Structure

```
A1_final/
├── setup_check.py          ← Run FIRST
├── requirements.txt
├── .env.example            ← Copy to .env
├── README.md
│
├── backend/
│   ├── main.py             FastAPI — all routes
│   ├── auth.py             JWT login/register
│   ├── database.py         SQLite tables
│   ├── models.py           Pydantic schemas
│   └── scraper.py          General mode catalog download
│
├── crew/
│   └── rag_chain.py        LangChain RAG chain (Ollama phi4-mini)
│
├── ingestion/
│   └── ingest.py           load → clean → chunk → embed → ChromaDB
│
├── tools/
│   └── retrieval_tool.py   ChromaDB vectorstore loader
│
├── app/
│   └── streamlit_app.py    Web UI
│
├── evaluation/
│   └── test_queries.py     25-query eval set
│
├── data/
│   ├── uploads/            (empty — filled at runtime)
│   ├── chroma_db/          (empty — created by ingest.py)
│   └── general_catalog/    (empty — filled by scraper.py)
│
└── logs/
    └── project_log.md
```

---

## Setup & Run

### Step 1 — Install Ollama + pull model (one-time, ~2.5GB download)
```powershell
# Download Ollama from: https://ollama.com/download
# Then in PowerShell:
ollama pull phi4-mini
```

### Step 2 — Create venv + install packages
```powershell
cd A1_final
python -m venv venv
.\venv\Scripts\activate        # if blocked: Set-ExecutionPolicy RemoteSigned -Scope CurrentUser
pip install -r requirements.txt --no-cache-dir --timeout 300
```

### Step 3 — Configure environment
```powershell
copy .env.example .env
# .env is already set to OLLAMA_MODEL=phi4-mini
# Change SECRET_KEY to any random string
```

### Step 4 — Run setup check
```powershell
python setup_check.py
# All checks must pass before continuing
```

### Step 5 — Start Ollama (keep this terminal open)
```powershell
ollama serve
```

### Step 6 — Start backend (new terminal)
```powershell
.\venv\Scripts\activate
uvicorn backend.main:app --reload --port 8000
```

### Step 7 — Start UI (new terminal)
```powershell
.\venv\Scripts\activate
streamlit run app/streamlit_app.py
```

### Step 8 — Open browser
```
http://localhost:8501
```
Register → Choose mode → Upload catalog or use General → Ask questions

---

## Using the System

### Upload Mode
1. Register/login
2. Choose "Upload My Catalog"
3. Upload your university's PDF/HTML/TXT catalog files
4. Click "Build Index" (1-3 min)
5. Fill in your student profile (program, batch, semester)
6. Ask questions

### General Mode
1. Register/login
2. Choose "General Planning"
3. System auto-downloads MIT OCW pages on first use
4. Ask questions

### If "Uploaded Documents Are Not Enough"
The system detected no relevant content for your query.
- Upload a more complete catalog (include prerequisite sections)
- Switch to General Planning mode
- Ask your academic advisor

---

## Run Evaluation
```powershell
# Create an eval user first via the UI, then:
python evaluation/test_queries.py --username eval_user --password yourpass --limit 5
# Full 25 queries:
python evaluation/test_queries.py --username eval_user --password yourpass
```

---

## Anti-Hallucination Controls
1. Evidence-only prompt — LLM instructed to use ONLY retrieved excerpts
2. Citation enforcement — every claim must include `[Doc | Section | file | chunk_id]`
3. NOT_IN_CATALOG response — explicit signal when answer is not in documents
4. MMR retrieval — diverse chunks, no redundant results
5. Low temperature (0.1) — deterministic, structured outputs
