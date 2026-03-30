import sys, os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BASE_DIR)

from ingestion.ingest import get_embeddings

def test_embeddings_shape():
    emb = get_embeddings()

    vec = emb.embed_query("Hello world")

    assert isinstance(vec, list)
    assert len(vec) > 0