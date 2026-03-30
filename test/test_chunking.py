import sys, os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BASE_DIR)

from ingestion.ingest import _chunk
from langchain_core.documents import Document

def test_chunking():
    docs = [
        Document(page_content="This is a test document. " * 100)
    ]

    chunks = _chunk(docs)

    assert len(chunks) > 0
    assert hasattr(chunks[0], "page_content")