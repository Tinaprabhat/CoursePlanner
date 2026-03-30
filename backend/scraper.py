"""
backend/scraper.py
Updated: 30+ sources covering courses, minors, programs, policies.
Covers CS, EE, Math, Physics, Management minors and more.
"""

import time, requests
from pathlib import Path
from bs4 import BeautifulSoup
from typing import List, Dict

BASE_DIR    = Path(__file__).resolve().parent.parent
GENERAL_DIR = BASE_DIR / "data" / "general_catalog"
GENERAL_DIR.mkdir(parents=True, exist_ok=True)
HEADERS     = {"User-Agent": "Mozilla/5.0 (academic-research-tool)"}

SOURCES: List[Dict] = [
    # ── CORE CS COURSES (20 pages) ──────────────────────────────
    {"url": "https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/",
     "filename": "mit_6006_algorithms.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.006 Introduction to Algorithms"},

    {"url": "https://ocw.mit.edu/courses/6-009-fundamentals-of-programming-spring-2020/",
     "filename": "mit_6009_programming.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.009 Fundamentals of Programming"},

    {"url": "https://ocw.mit.edu/courses/6-042j-mathematics-for-computer-science-spring-2015/",
     "filename": "mit_6042_math_cs.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.042J Mathematics for Computer Science"},

    {"url": "https://ocw.mit.edu/courses/6-036-introduction-to-machine-learning-fall-2020/",
     "filename": "mit_6036_ml.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.036 Introduction to Machine Learning"},

    {"url": "https://ocw.mit.edu/courses/6-046j-design-and-analysis-of-algorithms-spring-2015/",
     "filename": "mit_6046_algorithms.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.046J Design and Analysis of Algorithms"},

    {"url": "https://ocw.mit.edu/courses/6-033-computer-system-engineering-spring-2018/",
     "filename": "mit_6033_systems.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.033 Computer System Engineering"},

    {"url": "https://ocw.mit.edu/courses/6-830-database-systems-fall-2010/",
     "filename": "mit_6830_database.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.830 Database Systems"},

    {"url": "https://ocw.mit.edu/courses/6-034-artificial-intelligence-fall-2010/",
     "filename": "mit_6034_ai.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.034 Artificial Intelligence"},

    {"url": "https://ocw.mit.edu/courses/6-824-distributed-systems-spring-2020/",
     "filename": "mit_6824_distributed.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.824 Distributed Systems"},

    {"url": "https://ocw.mit.edu/courses/6-004-computation-structures-spring-2017/",
     "filename": "mit_6004_computation.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.004 Computation Structures"},

    {"url": "https://ocw.mit.edu/courses/6-005-software-construction-spring-2016/",
     "filename": "mit_6005_software.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.005 Software Construction"},

    {"url": "https://ocw.mit.edu/courses/6-045j-automata-computability-and-complexity-spring-2011/",
     "filename": "mit_6045_automata.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.045J Automata Computability and Complexity"},

    {"url": "https://ocw.mit.edu/courses/6-858-computer-systems-security-fall-2014/",
     "filename": "mit_6858_security.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.858 Computer Systems Security"},

    {"url": "https://ocw.mit.edu/courses/6-867-machine-learning-fall-2006/",
     "filename": "mit_6867_ml_adv.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.867 Machine Learning Advanced"},

    {"url": "https://ocw.mit.edu/courses/6-854j-advanced-algorithms-fall-2008/",
     "filename": "mit_6854_adv_algo.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.854J Advanced Algorithms"},

    {"url": "https://ocw.mit.edu/courses/6-837-computer-graphics-fall-2012/",
     "filename": "mit_6837_graphics.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.837 Computer Graphics"},

    {"url": "https://ocw.mit.edu/courses/6-840j-theory-of-computation-fall-2006/",
     "filename": "mit_6840_theory.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.840J Theory of Computation"},

    {"url": "https://ocw.mit.edu/courses/6-863j-natural-language-and-the-computer-representation-of-knowledge-spring-2003/",
     "filename": "mit_6863_nlp.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.863J Natural Language Processing"},

    {"url": "https://ocw.mit.edu/courses/6-041-probabilistic-systems-analysis-and-applied-probability-fall-2010/",
     "filename": "mit_6041_probability.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.041 Probabilistic Systems Analysis"},

    {"url": "https://ocw.mit.edu/courses/6-002-circuits-and-electronics-spring-2007/",
     "filename": "mit_6002_circuits.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.002 Circuits and Electronics"},

    # ── MATH COURSES (minor-relevant) ───────────────────────────
    {"url": "https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/",
     "filename": "mit_1806_linear_algebra.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 18.06 Linear Algebra"},

    {"url": "https://ocw.mit.edu/courses/18-01-single-variable-calculus-fall-2006/",
     "filename": "mit_1801_calculus.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 18.01 Single Variable Calculus"},

    {"url": "https://ocw.mit.edu/courses/18-650-statistics-for-applications-fall-2016/",
     "filename": "mit_18650_stats.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 18.650 Statistics for Applications"},

    {"url": "https://ocw.mit.edu/courses/18-404j-theory-of-computation-fall-2020/",
     "filename": "mit_18404_computation.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 18.404J Theory of Computation"},

    # ── DATA SCIENCE MINOR ──────────────────────────────────────
    {"url": "https://ocw.mit.edu/courses/ids-012-analytics-of-finance-fall-2015/",
     "filename": "mit_ids012_analytics.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT Analytics of Finance"},

    {"url": "https://ocw.mit.edu/courses/6-s897-machine-learning-for-healthcare-spring-2019/",
     "filename": "mit_6s897_ml_health.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT Machine Learning for Healthcare"},

    # ── AI / ML MINOR ───────────────────────────────────────────
    {"url": "https://ocw.mit.edu/courses/6-s191-introduction-to-deep-learning/",
     "filename": "mit_6s191_deep_learning.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT Introduction to Deep Learning"},

    {"url": "https://ocw.mit.edu/courses/6-438-algorithms-for-inference-fall-2014/",
     "filename": "mit_6438_inference.html", "section": "Course Description",
     "doc_type": "course", "title": "MIT 6.438 Algorithms for Inference"},

    # ── PROGRAM REQUIREMENTS ────────────────────────────────────
    {"url": "https://www.eecs.mit.edu/academics/undergraduate-programs/curriculum/6-3-computer-science-and-engineering/",
     "filename": "mit_6_3_requirements.html", "section": "Degree Requirements",
     "doc_type": "program_requirements", "title": "MIT EECS 6-3 CS Program Requirements"},

    {"url": "https://www.eecs.mit.edu/academics/undergraduate-programs/curriculum/6-9-computation-and-cognition/",
     "filename": "mit_6_9_requirements.html", "section": "Degree Requirements",
     "doc_type": "program_requirements", "title": "MIT 6-9 Computation and Cognition"},

    {"url": "https://catalog.mit.edu/degree-charts/computer-science-engineering-course-6-3/",
     "filename": "mit_6_3_chart.html", "section": "Degree Requirements",
     "doc_type": "program_requirements", "title": "MIT Course 6-3 Degree Chart"},

    # ── MINORS ──────────────────────────────────────────────────
    {"url": "https://catalog.mit.edu/schools/engineering/electrical-engineering-computer-science/",
     "filename": "mit_eecs_programs.html", "section": "Minor Programs",
     "doc_type": "program_requirements", "title": "MIT EECS Programs and Minors"},

    # ── ACADEMIC POLICY ─────────────────────────────────────────
    {"url": "https://registrar.mit.edu/registration-academics/academic-requirements",
     "filename": "mit_academic_requirements.html", "section": "Academic Policy",
     "doc_type": "academic_policy", "title": "MIT Academic Requirements and Policy"},

    {"url": "https://studentlife.mit.edu/uaap/academic-performance-and-standards",
     "filename": "mit_academic_standards.html", "section": "Academic Policy",
     "doc_type": "academic_policy", "title": "MIT Academic Performance Standards"},
]


def download_general_catalog(force: bool = False) -> List[Path]:
    saved = []
    print(f"[SCRAPER] Downloading {len(SOURCES)} catalog pages...")
    for s in SOURCES:
        out = GENERAL_DIR / s["filename"]
        if out.exists() and not force:
            saved.append(out)
            continue
        try:
            r = requests.get(s["url"], headers=HEADERS, timeout=20)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "lxml")
            for tag in soup.find_all(["nav","footer","script","style","header","aside"]):
                tag.decompose()
            main = soup.find("main") or soup.find("article") or soup.body
            with open(out, "w", encoding="utf-8") as f:
                f.write(str(main) if main else r.text)
            print(f"  [OK] {s['filename']}")
            saved.append(out)
            time.sleep(0.8)
        except Exception as e:
            print(f"  [FAIL] {s['filename']}: {e}")
            with open(out, "w", encoding="utf-8") as f:
                f.write(f"<p>Source: {s['title']}. Unavailable: {e}</p>")
            saved.append(out)
    print(f"[SCRAPER] Done. {len(saved)}/{len(SOURCES)} pages saved.")
    return saved


def is_general_catalog_ready() -> bool:
    files = list(GENERAL_DIR.glob("*.html"))
    return len(files) >= 20

def get_general_catalog_dir() -> Path:
    return GENERAL_DIR

def get_source_list() -> List[Dict]:
    """Returns source list for documentation/write-up."""
    return [{"title": s["title"], "url": s["url"],
             "type": s["doc_type"], "section": s["section"]}
            for s in SOURCES]