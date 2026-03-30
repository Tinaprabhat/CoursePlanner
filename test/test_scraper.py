import sys, os
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BASE_DIR)

from pathlib import Path

# adjust import if needed
from backend.scraper import get_general_catalog_dir
from ingestion.ingest import run_ingestion_for_general


def test_scraper_download():
    print("Testing scraper...")

    catalog_dir = get_general_catalog_dir()

    print("Catalog dir:", catalog_dir)

    assert catalog_dir.exists(), "Catalog directory not created"

    files = list(catalog_dir.rglob("*"))
    print("Files found:", len(files))

    assert len(files) > 0, "No files downloaded by scraper"


def test_ingestion_pipeline():
    print("Testing ingestion...")

    count = run_ingestion_for_general(reset=True)

    print("Vector count:", count)

    assert count != 0, "No vectors created (ingestion failed)"