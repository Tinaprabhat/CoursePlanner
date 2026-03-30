"""
crew/rag_chain.py
Pipeline improvements targeting eval failures:

PROBLEM 1 — Citations are placeholders like [Doc | Section | file | chunk_id]
FIX: Format docs to show CITE_AS tag clearly so model just copies it

PROBLEM 2 — Eligibility wrong (A02 says YES for zero-course student)
FIX: Stronger prompt with explicit 3-step reasoning:
     Step 1: List prereqs from catalog
     Step 2: Check student's completed courses against each prereq
     Step 3: Decide eligible only if ALL prereqs satisfied

PROBLEM 3 — Scorer marks correct answers wrong (A01 says Yes but scorer says wrong)
FIX: That's in run_eval.py — fixed separately

PROBLEM 4 — Context trimming cuts useful prereq info
FIX: Increase MAX_CONTEXT, smarter chunk formatting
"""

import os, sys
from pathlib import Path
from langchain_chroma import Chroma
from langchain_ollama import OllamaLLM
from sentence_transformers import SentenceTransformer
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv

load_dotenv()

BASE_DIR     = Path(__file__).resolve().parent.parent
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "tinyllama")
TOP_K        = 4          # slightly more chunks
MAX_CONTEXT  = 2500       # slightly more context

sys.path.insert(0, str(BASE_DIR))

MAJOR_TO_MINORS = {
    "cse": ["Data Science", "Artificial Intelligence", "Cybersecurity",
            "Internet of Things", "Cloud Computing", "Robotics"],
    "cs":  ["Data Science", "Artificial Intelligence", "Cybersecurity",
            "Internet of Things", "Cloud Computing", "Robotics"],
    "ee":  ["Power Systems", "VLSI Design", "Signal Processing",
            "Embedded Systems", "Renewable Energy", "Control Systems"],
    "ece": ["VLSI Design", "Signal Processing", "Embedded Systems",
            "Wireless Communications", "IoT", "Robotics"],
    "me":  ["Robotics", "Thermal Engineering", "Manufacturing",
            "Automotive Engineering", "Mechatronics"],
    "default": ["Data Science", "Artificial Intelligence", "Management",
                "Entrepreneurship", "Environmental Science"],
}


class CustomEmbedding:
    def __init__(self):
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
    def embed_documents(self, texts):
        return self.model.encode(texts, normalize_embeddings=True).tolist()
    def embed_query(self, text):
        return self.model.encode([text], normalize_embeddings=True)[0].tolist()

_emb = None
def _get_emb():
    global _emb
    if _emb is None:
        _emb = CustomEmbedding()
    return _emb

def _get_llm():
    return OllamaLLM(
        model=OLLAMA_MODEL,
        temperature=0.1,
        num_predict=1024,
        num_ctx=2048,
        base_url="http://localhost:11434",
    )

def _ensure_index(user_id: str, mode: str):
    if mode == "general":
        chroma_dir = BASE_DIR / "data" / "chroma_db" / "general"
        if not chroma_dir.exists() or not any(chroma_dir.rglob("*.sqlite3")):
            print("[AUTO] Downloading general catalog...")
            from backend.scraper import download_general_catalog
            download_general_catalog()
            from ingestion.ingest import run_ingestion_for_general
            run_ingestion_for_general()
    else:
        chroma_dir = BASE_DIR / "data" / "chroma_db" / user_id
        if not chroma_dir.exists() or not any(chroma_dir.rglob("*.sqlite3")):
            raise FileNotFoundError(
                "No catalog indexed. Upload your catalog files and build index first."
            )

def _get_vectorstore(user_id: str, mode: str) -> Chroma:
    if mode == "general":
        chroma_dir = BASE_DIR / "data" / "chroma_db" / "general"
        collection = "general_catalog"
    else:
        chroma_dir = BASE_DIR / "data" / "chroma_db" / user_id
        collection = f"user_{user_id}"
    return Chroma(
        persist_directory=str(chroma_dir),
        embedding_function=_get_emb(),
        collection_name=collection,
    )


def _format_docs(docs) -> str:
    """
    KEY FIX: Format docs so the citation is on the SAME LINE as content.
    Model sees: CITE[chunk_abc123] → content
    This makes it trivial to copy the citation — no guessing needed.
    """
    if not docs:
        return "NO_CATALOG_CONTENT_FOUND"
    parts = []
    total = 0
    for i, doc in enumerate(docs, 1):
        m = doc.metadata
        # Build citation string — this is what the model must copy
        chunk_id = m.get('chunk_id', 'unknown')
        src_file = m.get('source_file', '?')
        section  = m.get('section', 'General')
        title    = m.get('doc_title', 'Unknown')

        # Format: CITE[chunk_id] right before content — easy to copy
        cite_tag = f"CITE[{chunk_id} | {title} | {section} | {src_file}]"
        content  = doc.page_content.strip()[:500]
        entry    = f"--- Source {i} ---\n{cite_tag}\n{content}"

        if total + len(entry) > MAX_CONTEXT:
            break
        parts.append(entry)
        total += len(entry)
    return "\n\n".join(parts)


def _post_process(raw: str, mode: str) -> str:
    if not raw or not raw.strip():
        return ("## Answer / Plan\nNo response from model.\n\n"
                "## Assumptions / Not in Catalog\nCheck Ollama: ollama serve")
    if "NO_CATALOG_CONTENT_FOUND" in raw:
        return ("## Answer / Plan\n"
                "No relevant content found in your catalog.\n\n"
                "## Citations\nNone.\n\n"
                "## Clarifying Questions (if needed)\nNone.\n\n"
                "## Assumptions / Not in Catalog\n"
                "- Upload a more complete catalog\n"
                "- Or switch to General Planning mode\n"
                "- Contact your academic advisor")
    return raw


def get_available_minors(major: str) -> list:
    for key in MAJOR_TO_MINORS:
        if key in major.lower():
            return MAJOR_TO_MINORS[key]
    return MAJOR_TO_MINORS["default"]


# ─────────────────────────────────────────────────────────────
# MAIN RAG PROMPT
# Key fix: explicit 3-step reasoning for eligibility
# Forces NOT ELIGIBLE when student has no matching prereqs
# ─────────────────────────────────────────────────────────────
RAG_PROMPT = PromptTemplate.from_template("""You are a strict academic advisor. Answer ONLY from the catalog sources below.

STUDENT INFO:
{student_context}

SELECTED MINOR: {minor_context}

CATALOG SOURCES (use CITE tags for citations):
{context}

QUESTION: {question}

IMPORTANT INSTRUCTIONS:
1. For eligibility questions, follow these 3 steps:
   STEP 1: Find the prerequisites for the requested course in the sources above.
   STEP 2: Check each prerequisite against the student's completed courses.
   STEP 3: If ALL prerequisites are met → ELIGIBLE. If ANY are missing → NOT ELIGIBLE. If prerequisites not in sources → NEED MORE INFO.

2. For citations, copy the CITE tag exactly as shown: CITE[chunk_id | title | section | file]

3. If the answer is not in the sources: write NOT_IN_CATALOG: [what is missing]

4. If the student has NO completed courses and the course has prerequisites → they are NOT ELIGIBLE.

5. NEVER invent prerequisites. Only use what is in the sources above.

RESPOND IN THIS FORMAT:

## Answer / Plan
DECISION: [ELIGIBLE / NOT ELIGIBLE / NEED MORE INFO / NOT IN CATALOG]
[Your answer here]

## Why (Requirements / Prerequisites Satisfied)
STEP 1 - Prerequisites found in catalog: [list them]
STEP 2 - Student has completed: [list from student info]
STEP 3 - Match result: [which prereqs are met and which are missing]

## Citations
[Copy CITE tags from sources above for every claim]

## Clarifying Questions (if needed)
[1-3 questions if info missing, else: None]

## Assumptions / Not in Catalog
[What is missing + what to verify with advisor]

Disclaimer: Verify with your academic advisor before enrolling.
""")


MINOR_PROMPT = PromptTemplate.from_template("""You are an academic advisor. Recommend minors for a {major} student.

AVAILABLE MINORS: {available_minors}
STUDENT INFO: {student_context}
CATALOG SOURCES: {context}

Recommend top 3 minors from the available list. For each explain why it fits {major}.

## Recommended Minors for {major} Students

### 1. [Minor Name]
Why it fits: [explanation]
Typical courses: [2-3 areas]

### 2. [Minor Name]
Why it fits: [explanation]
Typical courses: [2-3 areas]

### 3. [Minor Name]
Why it fits: [explanation]
Typical courses: [2-3 areas]

Note: Confirm with your academic advisor.
""")


MINOR_PLAN_PROMPT = PromptTemplate.from_template("""You are an academic advisor. Answer ONLY from catalog sources below.

STUDENT MAJOR: {major}
SELECTED MINOR: {minor}
STUDENT INFO: {student_context}

CATALOG SOURCES:
{context}

Create a semester-wise plan for the {minor} minor with {major} major.
Copy CITE tags for every course mentioned.

## Minor Plan: {minor}

### Why This Minor Fits {major}
[2-3 sentences]

### Semester-wise Schedule
[breakdown by semester]

### Prerequisites
[list with CITE tags]

### Credit Summary
[total + fit with major load]

## Citations
[CITE tags]

## Assumptions / Not in Catalog
[what to verify]
""")


def run_minor_recommendation(major: str, user_id: str, mode: str,
                              student_context: str = "") -> tuple:
    available_minors = get_available_minors(major)
    try:
        _ensure_index(user_id=user_id, mode=mode)
        vs        = _get_vectorstore(user_id=user_id, mode=mode)
        retriever = vs.as_retriever(
            search_type="mmr",
            search_kwargs={"k": 2, "fetch_k": 5, "lambda_mult": 0.7}
        )
        chain = (
            {
                "context":          retriever | _format_docs,
                "major":            lambda _: major,
                "student_context":  lambda _: (student_context or "Not provided")[:200],
                "available_minors": lambda _: ", ".join(available_minors),
            }
            | MINOR_PROMPT | _get_llm() | StrOutputParser()
        )
        result = chain.invoke(f"minor recommendations for {major} student")
    except FileNotFoundError as e:
        result = f"## Error\n{e}"
    except Exception as e:
        result = (
            f"## Recommended Minors for {major} Students\n\n"
            f"_(Fallback — catalog error: {e})_\n\n"
        )
        for i, m in enumerate(available_minors[:3], 1):
            result += (f"### {i}. {m}\n"
                       f"Why it fits: {m} complements {major} with added specialization.\n\n")
    return result, available_minors


def run_minor_plan(major: str, minor: str, user_id: str, mode: str,
                   student_context: str = "") -> str:
    try:
        _ensure_index(user_id=user_id, mode=mode)
        vs        = _get_vectorstore(user_id=user_id, mode=mode)
        retriever = vs.as_retriever(
            search_type="mmr",
            search_kwargs={"k": TOP_K, "fetch_k": 8, "lambda_mult": 0.7}
        )
        chain = (
            {
                "context":         retriever | _format_docs,
                "major":           lambda _: major,
                "minor":           lambda _: minor,
                "student_context": lambda _: (student_context or "Not provided")[:200],
            }
            | MINOR_PLAN_PROMPT | _get_llm() | StrOutputParser()
        )
        return chain.invoke(f"{minor} minor courses requirements plan")
    except FileNotFoundError as e:
        return f"## Minor Plan: {minor}\n\n⚠️ {e}"
    except Exception as e:
        return (
            f"## Minor Plan: {minor}\n\n"
            f"Error: {e}\n\n"
            f"General guidance: {minor} minor typically requires 4-6 courses. "
            f"Check with your academic advisor."
        )


def run_rag_chain(query: str, mode: str, user_id: str,
                  student_context: str = "",
                  selected_minor: str = "") -> str:
    _ensure_index(user_id=user_id, mode=mode)
    vs        = _get_vectorstore(user_id=user_id, mode=mode)

    # Enhance query for better retrieval on prereq questions
    enhanced = query
    keywords = ["prerequisite", "eligible", "can i take", "enroll",
                 "completed", "required", "before taking"]
    if any(k in query.lower() for k in keywords):
        enhanced = f"prerequisite requirement eligibility {query}"

    retriever = vs.as_retriever(
        search_type="mmr",
        search_kwargs={"k": TOP_K, "fetch_k": 10, "lambda_mult": 0.6}
    )
    minor_context = (
        f"Student selected minor: {selected_minor}. Include minor courses."
        if selected_minor else "No minor selected."
    )
    chain = (
        {
            "context":         retriever | _format_docs,
            "question":        RunnablePassthrough(),
            "student_context": lambda _: (student_context or "Not provided")[:300],
            "minor_context":   lambda _: minor_context,
        }
        | RAG_PROMPT | _get_llm() | StrOutputParser()
    )
    return _post_process(chain.invoke(enhanced), mode)