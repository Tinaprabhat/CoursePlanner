import sys, os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BASE_DIR)

from crew.rag_chain import _get_llm

def test_llm_basic():
    llm = _get_llm()
    
    print("Calling LLM...")   # 👈 add this
    
    response = llm.invoke("Say hello in one line")
    
    print("Response:", response)   # 👈 add this

    assert isinstance(response, str)
    assert len(response) > 0
    