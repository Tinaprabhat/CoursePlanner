import sys, os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BASE_DIR)

from crew.rag_chain import run_rag_chain

def test_rag_pipeline():
    try:
        response = run_rag_chain(
            query="What is a prerequisite?",
            mode="general",
            user_id="test_user",
            student_context="CS student"
        )
    except FileNotFoundError:
        # acceptable if DB not built yet
        return

    assert isinstance(response, str)