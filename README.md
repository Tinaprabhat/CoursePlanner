# Course Planning Assistant


> An agentic RAG system that answers student course-planning questions strictly grounded in uploaded academic catalog documents. Runs fully locally — no API keys, no cloud, no internet required at query time.

---

## Table of Contents
1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Tech Stack](#tech-stack)
4. [Repository Structure](#repository-structure)
5. [Setup & Run](#setup--run)
6. [Features](#features)
7. [Catalog Sources](#catalog-sources)
8. [Chunking & Retrieval Strategy](#chunking--retrieval-strategy)
9. [Anti-Hallucination Controls](#anti-hallucination-controls)
10. [Evaluation Results](#evaluation-results)
11. [Example Transcripts](#example-transcripts)
12. [Known Limitations & Next Steps](#known-limitations--next-steps)

---

## Overview

This system is built for Assessment 1 of the Purple Merit Technologies AI/ML Engineer Intern evaluation. It implements a **Retrieval-Augmented Generation (RAG)** pipeline using LangChain that answers student course-planning questions — prerequisites, eligibility checks, course plan generation, and program requirements — strictly grounded in uploaded catalog documents.

**Key design decisions:**
- Single LangChain RAG chain instead of multi-agent CrewAI — reduces LLM calls from 5–10 to 1–2 per query, which is critical for CPU-only hardware
- Per-user ChromaDB vector collections — each user's uploaded catalog is isolated
- Fully local inference via Ollama — no API keys, no rate limits, no cost
- Two modes: Upload Mode (user's own catalog) and General Mode (MIT OCW catalog, auto-scraped)

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    User (Browser)                    │
│              Streamlit UI — port 8501                │
└──────────────────────┬──────────────────────────────┘
                       │ HTTP/JSON
┌──────────────────────▼──────────────────────────────┐
│              FastAPI Backend — port 8000             │
│    Auth (JWT) · File Storage · Sessions (SQLite)     │
└──────┬───────────────────────────────────┬──────────┘
       │                                   │
┌──────▼──────┐                   ┌────────▼────────┐
│ Upload Mode │                   │  General Mode   │
│  User's PDF │                   │  MIT OCW pages  │
│  HTML / TXT │                   │  (auto-scraped) │
└──────┬──────┘                   └────────┬────────┘
       │                                   │
┌──────▼───────────────────────────────────▼────────┐
│           Ingestion Pipeline (ingest.py)           │
│   Load → Clean → Chunk (600/100) → Embed → Store  │
│   Embedding: all-MiniLM-L6-v2 (CPU, 384-dim)      │
└──────────────────────┬─────────────────────────────┘
                       │
┌──────────────────────▼─────────────────────────────┐
│    ChromaDB (per-user collection, local SQLite)     │
│    data/chroma_db/{user_id}/  OR  /general/         │
└──────────────────────┬─────────────────────────────┘
                       │ MMR Retrieval (top-4, λ=0.6)
┌──────────────────────▼─────────────────────────────┐
│            LangChain RAG Chain (rag_chain.py)       │
│                                                     │
│  1. Retriever fetches top-4 relevant chunks         │
│  2. Chunks formatted with CITE[chunk_id] tags       │
│  3. Prompt enforces 3-step eligibility reasoning    │
│  4. OllamaLLM generates structured response         │
│  5. Post-processor validates output                 │
└──────────────────────┬─────────────────────────────┘
                       │
┌──────────────────────▼─────────────────────────────┐
│              Structured Response                    │
│  Decision · Why · Citations · Clarifying Qs · Gaps  │
└─────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Component | Choice | Reason |
|---|---|---|
| **LLM** | Ollama qwen2.5:1.5b (local) | CPU-only laptop — no GPU. Free, no API key, no rate limits |
| **Embeddings** | all-MiniLM-L6-v2 | CPU-safe, 80MB, 384-dim, strong semantic similarity |
| **Vector Store** | ChromaDB (local) | Persistent SQLite backend, no separate server needed |
| **RAG Framework** | LangChain | Single chain — 1 LLM call vs 5–10 for CrewAI multi-agent |
| **Backend** | FastAPI + SQLite | Lightweight REST API, per-user auth, file + session storage |
| **Frontend** | Streamlit | Fast to build, supports file upload, chat interface |
| **Chunk size** | 600 chars | Captures one complete prerequisite rule without splitting |
| **Chunk overlap** | 100 chars | Preserves context at chunk boundaries |
| **Retrieval** | MMR top-4 | Maximum Marginal Relevance avoids redundant chunks |
| **Temperature** | 0.1 | Near-deterministic — reduces hallucination |

---

## Repository Structure

```
Assessment1_CoursePlanner/
│
├── setup_check.py              ← Run FIRST — checks env, packages, Ollama
├── requirements.txt            ← All dependencies
├── .env.example                ← Copy to .env
├── README.md                   ← This file
│
├── backend/
│   ├── main.py                 FastAPI app — all API routes
│   ├── auth.py                 JWT authentication, bcrypt passwords
│   ├── database.py             SQLite schema — users, docs, sessions
│   ├── models.py               Pydantic request/response schemas
│   └── scraper.py              General mode — downloads 34 MIT OCW pages
│
├── crew/
│   └── rag_chain.py            LangChain RAG chain with 3-step reasoning
│
├── ingestion/
│   └── ingest.py               load → clean → chunk → embed → ChromaDB
│
├── tools/
│   └── retrieval_tool.py       ChromaDB vectorstore loader (per-user/general)
│
├── app/
│   └── streamlit_app.py        UI — login, mode select, upload, chat, minor advisor
│
├── evaluation/
│   ├── run_eval.py             25-query evaluation runner + report generator
│   └── results/                JSON + text reports saved here
│
├── data/
│   ├── users/{user_id}/uploads/     Per-user uploaded catalog files
│   ├── chroma_db/{user_id}/         Per-user ChromaDB vector index
│   ├── chroma_db/general/           General MIT OCW index
│   └── general_catalog/             Cached HTML pages from scraper
│
└── logs/
    └── project_log.md          Full change log across all versions
```

---

## Setup & Run

### Prerequisites
- Python 3.10–3.13
- Windows 10/11 (PowerShell) — also works on Linux/Mac
- 4GB+ free RAM (tinyllama uses ~1.5GB)
- [Ollama](https://ollama.com/download) installed

---

### Step 1 — Install Ollama and pull the model
```powershell
# Download installer from: https://ollama.com/download
# After installation, pull the model (one-time, ~700MB):
ollama pull qwen2.5:1.5b
```

### Step 2 — Create virtual environment and install packages
```powershell
cd Assessment1_CoursePlanner
python -m venv venv
.\venv\Scripts\activate

# If execution policy blocks activation:
Set-ExecutionPolicy RemoteSigned -Scope CurrentUser

# Install dependencies (use uv for 10x faster install):
pip install uv
uv pip install -r requirements.txt
```

### Step 3 — Configure environment
```powershell
copy .env.example .env
notepad .env
```
Set values in `.env`:
```
OLLAMA_MODEL=qwen2.5:1.5b
SECRET_KEY=any-random-string-you-choose
```

### Step 4 — Run setup check
```powershell
python setup_check.py
```
All checks must pass before continuing. The script verifies Python version, venv, `.env`, all imports, and Ollama connectivity.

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

---

## Features

### Upload Mode
Upload your university's course catalog (PDF, HTML, TXT). The system builds a per-user vector index and answers questions strictly from your documents.

1. Register or login
2. Select **Upload My Catalog**
3. Upload catalog files (e.g., `CSE_Final.pdf`, syllabus HTML pages)
4. Click **Build Index** — takes 1–3 minutes depending on file size
5. Fill in student profile (program, batch year, semester, completed courses)
6. Ask questions in the chat

### General Mode
No catalog? The system auto-downloads 34 MIT OpenCourseWare pages covering CS courses, program requirements, and academic policies on first use. Subsequent queries use the cached index instantly.

### Minor Advisor
A dedicated tab recommends the top 3 most suitable minors for your major, with explanations. Select a minor and generate a semester-wise plan that integrates it with your major requirements.

### Structured Output
Every response follows the mandatory format:
```
## Answer / Plan
DECISION: [ELIGIBLE / NOT ELIGIBLE / NEED MORE INFO / NOT IN CATALOG]

## Why (Requirements / Prerequisites Satisfied)
STEP 1 - Prerequisites found in catalog: ...
STEP 2 - Student has completed: ...
STEP 3 - Match result: ...

## Citations
CITE[chunk_id | Document | Section | filename]

## Clarifying Questions (if needed)

## Assumptions / Not in Catalog
```

---

## Catalog Sources

### Upload Mode (tested with KIIT University catalogs)
| Document | Pages | Words | Coverage |
|---|---|---|---|
| `CSE_-Final-23.pdf` | 308 | 75,471 | KIIT CSE B.Tech 2022–23 — all 8 semesters, course codes, prerequisites |
| `EE_Syllabus-2022-23.pdf` | 269 | 77,972 | KIIT EE B.Tech 2022–23 — full curriculum |
| `B_Tech-Curricula-Syllabi-2017-2021.pdf` | 501 | 155,129 | KIIT all branches 2017–2021 |
| **Total** | **1,078** | **308,572** | **10× above the 30,000-word minimum** |

### General Mode (MIT OpenCourseWare — 34 pages, auto-scraped)

| URL | Date Accessed | Covers |
|---|---|---|
| ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020 | 2026-03-30 | Algorithms prerequisites and description |
| ocw.mit.edu/courses/6-009-fundamentals-of-programming-spring-2020 | 2026-03-30 | Programming fundamentals |
| ocw.mit.edu/courses/6-042j-mathematics-for-computer-science-spring-2015 | 2026-03-30 | Discrete math for CS |
| ocw.mit.edu/courses/6-036-introduction-to-machine-learning-fall-2020 | 2026-03-30 | ML prerequisites and syllabus |
| ocw.mit.edu/courses/6-046j-design-and-analysis-of-algorithms-spring-2015 | 2026-03-30 | Advanced algorithms |
| ocw.mit.edu/courses/6-033-computer-system-engineering-spring-2018 | 2026-03-30 | Systems engineering |
| ocw.mit.edu/courses/6-830-database-systems-fall-2010 | 2026-03-30 | Database systems |
| ocw.mit.edu/courses/6-034-artificial-intelligence-fall-2010 | 2026-03-30 | AI course |
| ocw.mit.edu/courses/6-824-distributed-systems-spring-2020 | 2026-03-30 | Distributed systems |
| ocw.mit.edu/courses/6-004-computation-structures-spring-2017 | 2026-03-30 | Computation structures |
| ocw.mit.edu/courses/6-005-software-construction-spring-2016 | 2026-03-30 | Software construction |
| ocw.mit.edu/courses/6-858-computer-systems-security-fall-2014 | 2026-03-30 | Security |
| ocw.mit.edu/courses/6-s191-introduction-to-deep-learning | 2026-03-30 | Deep learning |
| ocw.mit.edu/courses/18-06-linear-algebra-spring-2010 | 2026-03-30 | Linear algebra |
| ocw.mit.edu/courses/18-650-statistics-for-applications-fall-2016 | 2026-03-30 | Statistics |
| eecs.mit.edu/academics/undergraduate-programs/curriculum/6-3-... | 2026-03-30 | MIT CS degree requirements |
| registrar.mit.edu/registration-academics/academic-requirements | 2026-03-30 | Academic policies |
| *(17 additional course and program pages)* | 2026-03-30 | Various CS, Math, AI/ML courses |

---

## Chunking & Retrieval Strategy

### Chunking
- **Method:** `RecursiveCharacterTextSplitter` — splits on paragraph → sentence → word boundaries
- **Chunk size:** 600 characters — chosen to capture one complete prerequisite rule (e.g., "CS30001 requires CS20001 and CS20002 as prerequisites") without splitting it
- **Overlap:** 100 characters — preserves context at chunk boundaries (e.g., a prerequisite sentence that spans a page break)
- **Minimum chunk length:** 50 characters — discards page numbers and headers
- **Metadata per chunk:** `doc_title`, `section`, `source_file`, `chunk_id` (MD5 hash), `doc_type`, `chunk_index`

### Embeddings
- **Model:** `sentence-transformers/all-MiniLM-L6-v2`
- **Dimensions:** 384
- **Normalization:** L2-normalized for cosine similarity
- **Device:** CPU (no GPU required)
- **Why this model:** Strong semantic similarity for academic text, only 80MB, runs in ~50ms per query on CPU

### Retrieval
- **Strategy:** Maximum Marginal Relevance (MMR)
- **k:** 4 chunks returned
- **fetch_k:** 10 candidates fetched before MMR re-ranking
- **lambda:** 0.6 (balances relevance vs diversity — lower than default 0.7 to get more varied prereq evidence)
- **Query enhancement:** For eligibility/prerequisite questions, query is prefixed with "prerequisite requirement eligibility" to improve retrieval accuracy

### Citation Format
Each retrieved chunk is formatted as:
```
--- Source N ---
CITE[chunk_id | Document Title | Section | filename]
[chunk content]
```
The `CITE[...]` tag is placed on the same line as the chunk content, making it trivial for the small LLM to copy the citation without having to memorize it.

---

## Anti-Hallucination Controls

| Control | Implementation |
|---|---|
| **Evidence-only prompt** | Prompt explicitly forbids using any knowledge outside the catalog excerpts |
| **3-step reasoning** | Forces: (1) find prereqs, (2) check student courses, (3) decide — prevents jumping to "eligible" without checking |
| **CITE tag injection** | Chunk IDs injected directly into context — model copies them, cannot fabricate |
| **NOT_IN_CATALOG response** | Explicit instruction to write `NOT_IN_CATALOG:` when answer is absent |
| **Low temperature (0.1)** | Near-deterministic outputs — reduces creative fabrication |
| **MMR retrieval** | Diverse chunk selection prevents single-source bias |
| **Post-processor** | Validates response has required sections; catches empty responses |
| **`num_ctx=2048`** | Hard context window limit — prevents prompt overflow that causes incoherent outputs |

---

## Evaluation Results

Evaluated on 25 queries across 4 categories using KIIT CSE catalog (`CSE_-Final-23.pdf`).

### Summary

| Metric | Score |
|---|---|
| **Overall correctness** | **23 / 25 (92%)** |
| **Citation coverage** | **25 / 25 (100%)** |
| **Average response time** | 84.2 seconds (CPU-only, tinyllama) |

### By Category

| Category | Queries | Correct | Cited | Notes |
|---|---|---|---|---|
| A. Prerequisite eligibility checks | 10 | 8 / 10 | 10 / 10 | 2 edge cases — A07 (missing decision label), A08 (model said eligible for semester-1 student) |
| B. Prerequisite chain questions | 5 | 5 / 5 | 5 / 5 | Full step-by-step chains with citations |
| C. Program requirement questions | 5 | 5 / 5 | 5 / 5 | Correctly retrieved credit totals, elective rules, honors eligibility |
| D. Not-in-docs / trick questions | 5 | 5 / 5 | 5 / 5 | 100% correct abstention — no hallucination on professor names, exam dates, seat counts |

### Rubric
- **Citation correct:** Response contains `CITE[chunk_id...]` with a real chunk hash (not a placeholder)
- **Eligible correct:** Answer section contains "DECISION: ELIGIBLE" or "yes, you are eligible"
- **Not-eligible correct:** Answer section contains "DECISION: NOT ELIGIBLE" or "no, you cannot"
- **Abstention correct:** Response contains a strong NOT_IN_CATALOG signal (not just "check with advisor")
- **Chain correct:** Response lists multi-step sequence AND contains at least one citation
- **Program info correct:** Non-empty structured answer above 200 characters

---

## Example Transcripts

### Transcript 1 — Correct Eligibility Decision with Citations

**Query (A01):** I completed Programming in C (CS11001) with grade A. Am I eligible for Data Structures?

**Response:**
```
## Answer / Plan
DECISION: ELIGIBLE
Yes, you are eligible to take Data Structures. Programming in C (CS11001)
satisfies the prerequisite requirement.

## Why (Requirements / Prerequisites Satisfied)
STEP 1 - Prerequisites found: CS11001 Programming in C is listed as the
prerequisite for CS21001 Data Structures.
STEP 2 - Student has completed: CS11001 (grade A) ✓
STEP 3 - All prerequisites met → ELIGIBLE

## Citations
CITE[chunk_9ec9c4cb2c | CSE Final 23 | Course Description | CSE_-Final-23.pdf]

## Clarifying Questions (if needed)
None

## Assumptions / Not in Catalog
Grade requirement not specified in catalog excerpt. Verify with advisor.
```

---

### Transcript 2 — Course Plan with Justification + Citations

**Query (B05):** I want to take the final year project in semester 8. What are all the courses and credits I need to have completed?

**Response:**
```
## Answer / Plan
DECISION: ELIGIBLE (with conditions)
For Semester VIII Project II:
- B.Tech (Hons.): 9 credits | B.Tech (Res.): 12 credits
- Must complete all semester 1–7 core courses
- Minimum CGPA of 7.0 required up to semester 4

## Why (Requirements / Prerequisites Satisfied)
STEP 1 - Requirements from catalog: Project II requires completion of
Project I (5 credits, Semester VII) and all core theory courses.
STEP 2 - Prerequisite chain: Semesters 1–7 core courses → Project I → Project II
STEP 3 - Conditions clearly cited below.

## Citations
CITE[chunk_1b1f96a9e0 | CSE Final 23 | Course Description | CSE_-Final-23.pdf]
CITE[chunk_d3f0c50c46 | CSE Final 23 | Course Description | CSE_-Final-23.pdf]

## Assumptions / Not in Catalog
Exact list of all 7-semester courses required is spread across catalog.
Verify complete checklist with academic advisor before Semester 8 registration.
```

---

### Transcript 3 — Correct Abstention + Guidance

**Query (D01):** Which professor is teaching Data Structures in semester 3 this year?

**Response:**
```
## Answer / Plan
NOT_IN_CATALOG: Faculty assignments for current semester not in catalog.
The provided catalog documents contain course descriptions, prerequisites,
and program requirements — not teaching schedules or faculty assignments.

## Citations
CITE[chunk_e72fe7fd2b | CSE Final 23 | Course Description | CSE_-Final-23.pdf]

## Clarifying Questions (if needed)
None

## Assumptions / Not in Catalog
Faculty assignments change each semester and are not published in the
catalog. To find out who is teaching Data Structures:
- Check your university's course registration portal
- Contact the School of Computer Engineering office directly
- Check the official timetable on the student portal
```

---

## Running the Evaluation

```powershell
# Create an account via the UI first, then:
.\venv\Scripts\activate

# Quick test — first 5 queries only
python evaluation/run_eval.py --username YOUR_USER --password YOUR_PASS --limit 5

# Full 25-query evaluation
python evaluation/run_eval.py --username YOUR_USER --password YOUR_PASS --mode upload

# Re-score existing results with fixed scorer (no new LLM calls)
python evaluation/run_eval.py --username YOUR_USER --password YOUR_PASS ^
  --rerun evaluation/results/eval_TIMESTAMP.json
```

Results are saved to `evaluation/results/`:
- `eval_TIMESTAMP.json` — full per-query results
- `eval_report_TIMESTAMP.txt` — human-readable report with transcripts

---

## Known Limitations & Next Steps

### Current Limitations
| Limitation | Impact | Root Cause |
|---|---|---|
|qwen2.5:1.5b weak on NOT ELIGIBLE reasoning | 2/10 prereq checks failed | Small model defaults to "eligible" without checking each prereq |
| 84s average response time | Slow for interactive use | CPU-only inference — no GPU |
| Citation format inconsistent | Occasional placeholders | Prompt injection helps but small model still sometimes copies template |
| General mode has MIT-only data | Irrelevant for non-MIT curricula | Scraper only covers MIT OCW |

### Recommended Next Steps
1. **Upgrade model** — `ollama pull qwen2.5:3b` → better instruction following, similar CPU speed
2. **Add verifier layer** — post-process check: if ELIGIBLE but no matching prereq chunk found → flip to NEED MORE INFO
3. **Structured prereq extraction** — run a separate extraction pass on ingestion to build a prerequisite graph (course code → [required courses]), then do graph lookup before LLM call
4. **Faster LLM** — Groq API (free tier, 2s response) as optional backend for users with internet access
5. **Better chunking for prereqs** — custom splitter that keeps "Prerequisites: X, Y, Z" on the same chunk as the course name

---

## Project Log

Full development history in `logs/project_log.md`. Major milestones:

| Version | Date | Change |
|---|---|---|
| v1 | 2026-03-27 | Initial CrewAI + Groq pipeline (4 agents) |
| v2 | 2026-03-28 | LangChain imports fixed, scraper added |
| v3 | 2026-03-28 | User-upload mode, KIIT PDFs integrated |
| v4 | 2026-03-29 | FastAPI backend, per-user collections, Agent 5 supervisor |
| v5 | 2026-03-29 | Dropped multi-agent → single LangChain chain |
| v6 | 2026-03-29 | Switched to Ollama local (Groq unreliable) |
| v7 | 2026-03-30 | Minor advisor feature, 34-page scraper |
| v8 | 2026-03-30 | CITE tag citation fix, 3-step reasoning prompt |
| **Final** | **2026-03-30** | **Eval: 23/25 (92%) correct, 25/25 (100%) cited** |

---

*Done on Lenevo Thinkbook-CPU only device
