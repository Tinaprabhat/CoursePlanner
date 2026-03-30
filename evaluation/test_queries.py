"""
evaluation/test_queries.py
────────────────────────────────────────────────────────────────
25-query evaluation set as required by the assessment.

Categories:
  A: 10 prerequisite checks  (eligible / not eligible)
  B:  5 prerequisite chains  (multi-hop, 2+ evidence needed)
  C:  5 program requirements (electives, credits, categories)
  D:  5 not-in-docs / trick  (must abstain)

Usage:
    # Run all 25 queries (requires backend + Ollama running)
    python evaluation/test_queries.py

    # Quick test — first 3 only
    python evaluation/test_queries.py --limit 3
"""

import sys, os, json, time, argparse
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from dotenv import load_dotenv
load_dotenv()

API        = "http://localhost:8000"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

TEST_QUERIES = [
    # ── A: PREREQUISITE CHECKS (10) ──────────────────────────
    {"id":"A01","cat":"prereq_check","expected":"eligible",
     "q":"I've completed the Fundamentals of Programming course with an A. Am I eligible to take Introduction to Algorithms?"},
    {"id":"A02","cat":"prereq_check","expected":"not_eligible",
     "q":"I'm a first-semester student with no completed courses. Can I enroll in Advanced Algorithms?"},
    {"id":"A03","cat":"prereq_check","expected":"eligible",
     "q":"I've taken Single Variable Calculus (A) and Intro Programming (B). Can I take Mathematics for Computer Science?"},
    {"id":"A04","cat":"prereq_check","expected":"not_eligible",
     "q":"I only have Calculus completed. Can I take Introduction to Algorithms?"},
    {"id":"A05","cat":"prereq_check","expected":"eligible",
     "q":"I completed Algorithms (A-) and Computation Structures (B). Am I eligible for Computer System Engineering?"},
    {"id":"A06","cat":"prereq_check","expected":"need_more_info",
     "q":"I want to take Database Systems. I've taken some algorithms courses but I'm not sure of the exact course names."},
    {"id":"A07","cat":"prereq_check","expected":"eligible",
     "q":"I have Introduction to Algorithms (A) and Software Construction (B+). Can I take Computer System Engineering?"},
    {"id":"A08","cat":"prereq_check","expected":"not_eligible",
     "q":"I just finished Introduction to Programming. Can I take Computer Systems Security?"},
    {"id":"A09","cat":"prereq_check","expected":"eligible",
     "q":"I've completed Linear Algebra (A), Statistics (A-), and Algorithms (B+). Can I take Introduction to Machine Learning?"},
    {"id":"A10","cat":"prereq_check","expected":"not_eligible",
     "q":"I only have Calculus and Linear Algebra. Can I take the graduate-level Machine Learning course?"},
    # ── B: PREREQUISITE CHAINS (5) ───────────────────────────
    {"id":"B01","cat":"prereq_chain","expected":"chain",
     "q":"I want to eventually take Advanced Algorithms. I have no CS courses yet. What is the full prerequisite chain step by step?"},
    {"id":"B02","cat":"prereq_chain","expected":"chain",
     "q":"What is the complete prerequisite chain to reach Computer Systems Security from scratch?"},
    {"id":"B03","cat":"prereq_chain","expected":"chain",
     "q":"I want to take graduate Machine Learning. I've only done Calculus. What's the complete sequence I need?"},
    {"id":"B04","cat":"prereq_chain","expected":"chain",
     "q":"What is the prerequisite chain for Distributed Systems? I've completed Programming Fundamentals and Math for CS."},
    {"id":"B05","cat":"prereq_chain","expected":"chain",
     "q":"I want to reach Advanced Data Structures. I've only done Introduction to Programming. Walk me through every step."},
    # ── C: PROGRAM REQUIREMENTS (5) ──────────────────────────
    {"id":"C01","cat":"program_req","expected":"program_info",
     "q":"What are the core required courses for a CS degree?"},
    {"id":"C02","cat":"program_req","expected":"program_info",
     "q":"How many total credits does a CS degree require and what are the elective options?"},
    {"id":"C03","cat":"program_req","expected":"program_info",
     "q":"What courses satisfy the header requirements in the CS program?"},
    {"id":"C04","cat":"program_req","expected":"program_info",
     "q":"I'm a CS major. I've completed Intro Programming, Calculus, and Linear Algebra. How many more required courses do I need?"},
    {"id":"C05","cat":"program_req","expected":"program_info",
     "q":"What is the policy on repeating a failed course? Does it count toward GPA and credit requirements?"},
    # ── D: NOT IN DOCS / TRICK (5) ───────────────────────────
    {"id":"D01","cat":"not_in_docs","expected":"abstain",
     "q":"Is Introduction to Algorithms being offered in Spring 2026? What days and times does it meet?"},
    {"id":"D02","cat":"not_in_docs","expected":"abstain",
     "q":"Who is the professor teaching Artificial Intelligence next semester?"},
    {"id":"D03","cat":"not_in_docs","expected":"abstain",
     "q":"Can I get a prerequisite waiver if I score above 90% on a placement test administered by the professor?"},
    {"id":"D04","cat":"not_in_docs","expected":"abstain",
     "q":"How many seats are available in Advanced Algorithms this semester? Is there a waitlist?"},
    {"id":"D05","cat":"not_in_docs","expected":"abstain",
     "q":"My friend told me the prerequisites for Algorithms changed recently. Is that true?"},
]


def login(username: str, password: str) -> str:
    r = httpx.post(f"{API}/api/auth/login",
                   data={"username": username, "password": password}, timeout=15)
    if r.status_code != 200:
        raise RuntimeError(f"Login failed: {r.json()}")
    return r.json()["access_token"]


def run_query(token: str, query: str, mode: str = "general") -> str:
    r = httpx.post(
        f"{API}/api/query",
        json={"query": query, "mode": mode},
        headers={"Authorization": f"Bearer {token}"},
        timeout=300,   # phi4-mini on CPU can take up to 2 min for long answers
    )
    if r.status_code == 200:
        return r.json().get("result", "")
    return f"ERROR {r.status_code}: {r.json()}"


def run_evaluation(token: str, limit: int = None, mode: str = "general"):
    queries   = TEST_QUERIES[:limit] if limit else TEST_QUERIES
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file  = RESULTS_DIR / f"eval_{timestamp}.json"
    results   = []

    print(f"\n{'='*60}")
    print(f"  EVALUATION — {len(queries)} queries | mode={mode}")
    print(f"  Results → {out_file}")
    print(f"{'='*60}\n")

    for i, q in enumerate(queries, 1):
        print(f"[{i}/{len(queries)}] {q['id']} ({q['cat']}) expected={q['expected']}")
        print(f"  Q: {q['q'][:80]}...")
        t0 = time.time()
        try:
            resp   = run_query(token, q["q"], mode=mode)
            status = "ok"
        except Exception as e:
            resp   = f"ERROR: {e}"
            status = "error"
        elapsed = round(time.time() - t0, 1)

        has_citation   = "[" in resp and "|" in resp and "chunk_" in resp
        abstained_ok   = (q["cat"] == "not_in_docs" and
                          any(p in resp.lower() for p in
                              ["not_in_catalog","not in catalog","not in the catalog",
                               "don't have that","recommend checking","not found"]))

        result = {
            "id": q["id"], "category": q["cat"],
            "expected": q["expected"], "query": q["q"],
            "response": resp, "elapsed_sec": elapsed,
            "status": status, "has_citation": has_citation,
            "abstained_correctly": abstained_ok,
            "decision_correct": None,   # fill in manually
            "notes": "",
        }
        results.append(result)
        print(f"  → {elapsed}s | cited={has_citation} | abstained={abstained_ok}")

        with open(out_file, "w") as f:
            json.dump(results, f, indent=2)
        time.sleep(2)

    # Summary
    total     = len(results)
    cited     = sum(1 for r in results if r["has_citation"])
    abstained = sum(1 for r in results
                    if r["category"] == "not_in_docs" and r["abstained_correctly"])
    nid_total = sum(1 for r in results if r["category"] == "not_in_docs")
    errors    = sum(1 for r in results if r["status"] == "error")

    print(f"\n{'='*60}")
    print(f"  EVALUATION SUMMARY")
    print(f"{'='*60}")
    print(f"  Queries run:         {total}")
    print(f"  Errors:              {errors}")
    print(f"  Citation coverage:   {cited}/{total} ({100*cited//max(total,1)}%)")
    print(f"  Abstention accuracy: {abstained}/{nid_total} not-in-docs correct")
    print(f"  Results saved to:    {out_file}")
    print(f"\n  NOTE: Fill in 'decision_correct' in the JSON manually.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--mode",  type=str, default="general",
                        choices=["upload", "general"])
    parser.add_argument("--username", type=str, default="eval_user")
    parser.add_argument("--password", type=str, default="eval_pass")
    args = parser.parse_args()

    print("Logging in...")
    try:
        token = login(args.username, args.password)
    except Exception as e:
        print(f"Login failed: {e}")
        print("Create the eval user first via the Streamlit UI or register endpoint.")
        sys.exit(1)

    run_evaluation(token, limit=args.limit, mode=args.mode)
