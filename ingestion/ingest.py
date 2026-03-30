"""
ingestion/ingest.py
────────────────────────────────────────────────────────────────
RAG ingestion pipeline — load → clean → chunk → embed → ChromaDB
Works for both user-uploaded catalogs and general MIT catalog.
"""

import re, json, hashlib
from pathlib import Path
from typing import List

from tqdm import tqdm
from langchain_community.document_loaders import (
    BSHTMLLoader, TextLoader, PDFPlumberLoader
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from sentence_transformers import SentenceTransformer
from langchain_chroma import Chroma

BASE_DIR      = Path(__file__).resolve().parent.parent
EMBED_MODEL   = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE    = 600
CHUNK_OVERLAP = 100
BATCH_SIZE    = 50


# ✅ Embedding wrapper
class CustomEmbedding:
    def __init__(self):
        print("[EMBED] Loading all-MiniLM-L6-v2 (~80MB, CPU-safe)...")
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def embed_documents(self, texts):
        return self.model.encode(texts, normalize_embeddings=True).tolist()

    def embed_query(self, text):
        return self.model.encode([text], normalize_embeddings=True)[0].tolist()


_emb = None
def get_embeddings():
    global _emb
    if _emb is None:
        _emb = CustomEmbedding()
    return _emb


# ✅ NEW: Safe reset without deleting DB
def _clear_collection(chroma_dir: Path, collection: str):
    try:
        vs = Chroma(
            persist_directory=str(chroma_dir),
            embedding_function=get_embeddings(),
            collection_name=collection,
        )
        vs._collection.delete(where={})   # clear all data
        print(f"[INGEST] Cleared collection: {collection}")
    except Exception as e:
        print(f"[WARN] Could not clear collection: {e}")


def _guess_doc_type(filename: str) -> str:
    n = filename.lower()
    if any(w in n for w in ["policy","grading","academic","rule","enrollment"]):
        return "academic_policy"
    if any(w in n for w in ["program","degree","major","requirement","curriculum"]):
        return "program_requirements"
    return "course"

def _guess_section(filename: str) -> str:
    n = filename.lower()
    if "policy" in n or "grading" in n: return "Academic Policy"
    if "requirement" in n or "program" in n: return "Degree Requirements"
    return "Course Description"


def _load_files(directory: Path, label: str = "catalog") -> List[Document]:
    docs  = []
    files = [f for f in directory.rglob("*")
             if f.suffix.lower() in {".pdf",".html",".htm",".txt"}]
    if not files:
        print(f"[INGEST] No files found in {directory}")
        return []
    print(f"[INGEST] Loading {len(files)} file(s) from {directory.name}/")
    for fpath in tqdm(files, desc=f"Loading {label}"):
        try:
            s = fpath.suffix.lower()
            if s == ".pdf":
                loaded = PDFPlumberLoader(str(fpath)).load()
            elif s in (".html", ".htm"):
                loaded = BSHTMLLoader(str(fpath), open_encoding="utf-8").load()
            else:
                loaded = TextLoader(str(fpath), encoding="utf-8").load()
            for doc in loaded:
                doc.metadata.update({
                    "source_file": fpath.name,
                    "doc_title":   fpath.stem.replace("_"," ").replace("-"," ").title(),
                    "source_url":  f"local://{fpath.name}",
                    "section":     _guess_section(fpath.name),
                    "doc_type":    _guess_doc_type(fpath.name),
                })
            docs.extend(loaded)
        except Exception as e:
            print(f"  [WARN] {fpath.name}: {e}")
    print(f"[INGEST] Loaded {len(docs)} page(s).")
    return docs


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\u2019","'").replace("\u2013","-").replace("\u2014","-")
    text = re.sub(r"-\s*\d+\s*-", " ", text)
    text = re.sub(r"[Pp]age\s+\d+\s*(of\s+\d+)?", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _chunk(docs: List[Document]) -> List[Document]:
    cleaned = []
    for doc in docs:
        doc.page_content = _clean(doc.page_content)
        if len(doc.page_content.strip()) > 50:
            cleaned.append(doc)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""], length_function=len,
    )
    chunks = splitter.split_documents(cleaned)
    for i, c in enumerate(chunks):
        c.metadata["chunk_id"]    = hashlib.md5(c.page_content.encode()).hexdigest()[:10]
        c.metadata["chunk_index"] = i
    avg = sum(len(c.page_content) for c in chunks) // max(len(chunks), 1)
    print(f"[INGEST] {len(chunks)} chunks (avg {avg} chars).")
    return chunks


def _store(chunks: List[Document], chroma_dir: Path, collection: str) -> Chroma:
    chroma_dir.mkdir(parents=True, exist_ok=True)
    vs = None
    for i in tqdm(range(0, len(chunks), BATCH_SIZE), desc="Storing to ChromaDB"):
        batch = chunks[i : i + BATCH_SIZE]
        if vs is None:
            vs = Chroma.from_documents(
                documents=batch, embedding=get_embeddings(),
                persist_directory=str(chroma_dir), collection_name=collection,
            )
        else:
            vs.add_documents(batch)
    count = vs._collection.count()
    print(f"[INGEST] ChromaDB ready — {count} vectors stored.")
    return vs


# ── PUBLIC API ────────────────────────────────────────────────────
def run_ingestion_for_user(upload_dir: Path, chroma_dir: Path,
                            user_id: str, reset: bool = True) -> int:
    print(f"\n[INGEST] Building index for user: {user_id}")

    if reset and chroma_dir.exists():
        _clear_collection(chroma_dir, f"user_{user_id}")   # ✅ FIXED

    docs   = _load_files(upload_dir, label="user catalog")
    chunks = _chunk(docs)

    if not chunks:
        print("[INGEST] No content extracted.")
        return 0

    vs = _store(chunks, chroma_dir, collection=f"user_{user_id}")
    return vs._collection.count()


def run_ingestion_for_general(reset: bool = False) -> int:
    from backend.scraper import get_general_catalog_dir

    general_dir = get_general_catalog_dir()
    chroma_dir  = BASE_DIR / "data" / "chroma_db" / "general"

    if not reset and chroma_dir.exists() and any(chroma_dir.rglob("*.sqlite3")):
        print("[INGEST] General catalog already indexed.")
        return -1

    if reset and chroma_dir.exists():
        _clear_collection(chroma_dir, "general_catalog")   # ✅ FIXED

    docs   = _load_files(general_dir, label="general catalog")
    chunks = _chunk(docs)

    if not chunks:
        return 0

    vs = _store(chunks, chroma_dir, collection="general_catalog")
    return vs._collection.count()