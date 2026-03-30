"""
setup_check.py
────────────────────────────────────────────────────────────────
Run this FIRST before anything else.
Checks Python, venv, .env, dependencies, Ollama, and imports.

Usage:
    python setup_check.py
"""

import sys
import subprocess
import os
import json

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(SCRIPT_DIR)

print("=" * 60)
print("  COURSE PLANNING RAG ASSISTANT — SETUP CHECK")
print("=" * 60)
print(f"  Project dir: {SCRIPT_DIR}\n")

all_ok = True

# ── 1. Python version ──────────────────────────────────────────
v = sys.version_info
print(f"[1] Python {v.major}.{v.minor}.{v.micro}", end="  ")
if v.major == 3 and 10 <= v.minor <= 13:
    print("OK")
else:
    print("WARNING — need Python 3.10-3.13")
    all_ok = False

# ── 2. Virtual environment ─────────────────────────────────────
in_venv = (
    hasattr(sys, "real_prefix") or
    (hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix)
)
print(f"[2] Venv active: {in_venv}", end="  ")
if in_venv:
    print("OK")
else:
    print("NOT ACTIVE")
    venv_path = os.path.join(SCRIPT_DIR, "venv")
    if not os.path.exists(venv_path):
        print("    Creating venv...")
        subprocess.run([sys.executable, "-m", "venv", "venv"], check=True)
    print("\n  *** Activate venv first, then re-run this script: ***")
    print("  .\\venv\\Scripts\\activate")
    print("  python setup_check.py\n")
    sys.exit(0)

# ── 3. Upgrade pip ─────────────────────────────────────────────
print("[3] Upgrading pip...", end="  ")
subprocess.run([sys.executable, "-m", "pip", "install",
                "--upgrade", "pip", "-q"], check=False)
print("OK")

# ── 4. .env file ───────────────────────────────────────────────
print("[4] Checking .env...", end="  ")
env_path = os.path.join(SCRIPT_DIR, ".env")
if not os.path.exists(env_path):
    import shutil
    ex = os.path.join(SCRIPT_DIR, ".env.example")
    if os.path.exists(ex):
        shutil.copy(ex, env_path)
        print("Created from .env.example")
    else:
        with open(env_path, "w") as f:
            f.write("OLLAMA_MODEL=phi4-mini\nSECRET_KEY=changeme\n")
        print("Created template")
else:
    print("OK")

# ── 5. Install dependencies ────────────────────────────────────
print("[5] Installing from requirements.txt...")
req = os.path.join(SCRIPT_DIR, "requirements.txt")
if os.path.exists(req):
    r = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", req,
         "--no-cache-dir", "-q"],
        capture_output=True, text=True
    )
    if r.returncode == 0:
        print("    All packages installed OK")
    else:
        for line in r.stderr.splitlines():
            if "ERROR" in line or "error" in line.lower():
                print(f"    {line}")
        all_ok = False
else:
    print("    requirements.txt not found!")
    all_ok = False

# ── 6. Import tests ────────────────────────────────────────────
print("[6] Testing imports...")
checks = {
    "chromadb":              "ChromaDB",
    "sentence_transformers": "SentenceTransformers",
    "langchain_community":   "LangChain Community",
    "langchain_ollama":      "LangChain Ollama",
    "fastapi":               "FastAPI",
    "sqlalchemy":            "SQLAlchemy",
    "dotenv":                "python-dotenv",
    "pdfplumber":            "pdfplumber",
    "bs4":                   "BeautifulSoup4",
    "streamlit":             "Streamlit",
    "httpx":                 "httpx",
    "passlib":               "passlib",
    "jose":                  "python-jose",
}
for mod, label in checks.items():
    try:
        __import__(mod)
        print(f"    {label:28s}: OK")
    except ImportError as e:
        print(f"    {label:28s}: MISSING — {e}")
        all_ok = False

# ── 7. Ollama check ────────────────────────────────────────────
print("[7] Checking Ollama...")
try:
    import httpx
    r = httpx.get("http://localhost:11434/api/tags", timeout=3)
    if r.status_code == 200:
        models = [m["name"] for m in r.json().get("models", [])]
        print(f"    Ollama running. Models: {models if models else 'none pulled yet'}")
        if not any("phi4-mini" in m for m in models):
            print("    phi4-mini not found. Run: ollama pull phi4-mini")
            all_ok = False
        else:
            print("    phi4-mini: READY")
    else:
        raise Exception(f"status {r.status_code}")
except Exception as e:
    print(f"    Ollama NOT running: {e}")
    print("    1. Install: https://ollama.com/download")
    print("    2. Run in a separate terminal: ollama serve")
    print("    3. Pull model: ollama pull phi4-mini")
    all_ok = False

# ── 8. Data directories ────────────────────────────────────────
print("[8] Checking data directories...")
for d in ["data/uploads", "data/chroma_db", "data/general_catalog",
          "logs", "outputs"]:
    path = os.path.join(SCRIPT_DIR, d)
    os.makedirs(path, exist_ok=True)
    print(f"    {d}: OK")

# ── Summary ────────────────────────────────────────────────────
print("\n" + "=" * 60)
if all_ok:
    print("  ALL CHECKS PASSED!")
    print("\n  Next steps:")
    print("  1. Make sure Ollama is running: ollama serve")
    print("  2. Start backend:  uvicorn backend.main:app --reload --port 8000")
    print("  3. Start UI:       streamlit run app/streamlit_app.py")
else:
    print("  SOME CHECKS FAILED — fix issues above then re-run")
print("=" * 60)
