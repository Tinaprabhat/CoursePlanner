"""
tools/retrieval_tool.py
ChromaDB retrieval — routes to correct collection based on user + mode.
"""

from pathlib import Path
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

BASE_DIR    = Path(__file__).resolve().parent.parent
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

_emb = None
def _get_emb() -> HuggingFaceEmbeddings:
    global _emb
    if _emb is None:
        _emb = HuggingFaceEmbeddings(
            model_name=EMBED_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
    return _emb


def get_vectorstore(user_id: str, mode: str = "upload") -> Chroma:
    """
    Returns the correct ChromaDB collection.
      mode='upload'  → data/chroma_db/{user_id}/
      mode='general' → data/chroma_db/general/
    """
    if mode == "general":
        chroma_dir = BASE_DIR / "data" / "chroma_db" / "general"
        collection = "general_catalog"
    else:
        chroma_dir = BASE_DIR / "data" / "chroma_db" / user_id
        collection = f"user_{user_id}"

    if not chroma_dir.exists():
        raise FileNotFoundError(
            f"No index at {chroma_dir}. "
            "Upload catalog files and build the index first."
        )
    return Chroma(
        persist_directory=str(chroma_dir),
        embedding_function=_get_emb(),
        collection_name=collection,
    )
