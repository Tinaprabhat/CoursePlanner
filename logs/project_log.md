# Project Log — Course Planning RAG Assistant
# Assessment 1 | Purple Merit Technologies

---

[2026-03-27 | INIT] Project started.

[2026-03-28 | V1] Core RAG pipeline built.
  Stack: CrewAI + Groq (Llama 3.1 70B) + ChromaDB + all-MiniLM-L6-v2
  4 agents: Intake → Retriever → Planner → Verifier

[2026-03-28 | V2] Import fixes.
  langchain.text_splitter → langchain_text_splitters
  langchain_community.embeddings → langchain_huggingface

[2026-03-29 | V3] Removed MIT scraper, added user-upload mode.
  User drops own catalog into data/uploads/
  ingest.py reads from uploads/ instead of scraping

[2026-03-29 | V4] Major redesign.
  Added FastAPI backend (auth, file storage, sessions)
  Added Agent 5 (Supervisor) — user-facing orchestrator
  Added Upload mode vs General mode routing
  Per-user ChromaDB collections (data/chroma_db/{user_id}/)
  SQLite DB for users/sessions/docs
  Streamlit UI: login, mode selector, context form, chat

[2026-03-29 | V5-GEMINI] Switched from CrewAI multi-agent to single LangChain chain.
  Reason: 5 agents = 5-10 LLM calls → burns free tier quota fast
  LLM: Gemini 2.5 Flash API (free, 250 req/day)

[2026-03-29 | FINAL] Switched from Gemini API to Ollama phi4-mini (local).
  Reason: Groq unreliable, Gemini rate-limited, Ollama = no API key needed
  Model: phi4-mini (3.8B, ~15-20 tok/s on CPU, 3.5GB RAM)
  Architecture: 1 LangChain RAG chain, not multi-agent
  Removed: crewai, agents/, langchain-groq, google-generativeai
  Added: langchain-ollama
  All other files (backend, ingestion, tools, UI) unchanged

FINAL STACK:
  LLM:        Ollama phi4-mini (local, free, no API key)
  Embeddings: all-MiniLM-L6-v2 (CPU, 80MB)
  Vector DB:  ChromaDB (local SQLite)
  Backend:    FastAPI + SQLite
  Frontend:   Streamlit
  Framework:  LangChain (single RAG chain)
