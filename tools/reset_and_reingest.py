#!/usr/bin/env python3
"""Delete OpenSearch index, restore docs from ingested/, and re-ingest.

Use when you have duplicates or want a clean slate.
Run from repo root: python tools/reset_and_reingest.py
"""

import shutil
import subprocess
import sys
import time
from pathlib import Path

# Add repo root to path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

SUPPORTED = {".txt", ".md", ".pdf"}


def restore_docs(ingested_dir: Path, docs_dir: Path) -> int:
    """Copy .txt, .md, .pdf from ingested/ back to docs/. Returns count restored."""
    if not ingested_dir.is_dir():
        return 0
    restored = 0
    for f in ingested_dir.rglob("*"):
        if f.is_file() and f.suffix.lower() in SUPPORTED:
            rel = f.relative_to(ingested_dir)
            dest = docs_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
            restored += 1
    return restored


def delete_index(index: str) -> bool:
    """Delete OpenSearch index if it exists. Returns True if deleted."""
    from common.opensearch_client import _get_client

    client = _get_client()
    if client.indices.exists(index=index):
        client.indices.delete(index=index)
        return True
    return False


def run_ingest(docs_dir: Path, index: str, delay_after_delete: int = 30) -> int:
    """Run ingest pipeline. Returns subprocess return code."""
    if delay_after_delete > 0:
        print(f"   Waiting {delay_after_delete}s for index delete to propagate...")
        time.sleep(delay_after_delete)
    result = subprocess.run(
        [sys.executable, "-m", "ingest.ingest", "--docs", str(docs_dir), "--index", index],
        cwd=REPO_ROOT,
    )
    return result.returncode


def main() -> None:
    docs_dir = REPO_ROOT / "docs"
    ingested_dir = REPO_ROOT / "ingested"
    index = "rag-chunks"

    print("1. Restoring docs from ingested/ -> docs/")
    restored = restore_docs(ingested_dir, docs_dir)
    print(f"   Restored {restored} file(s)" if restored else "   ingested/ empty or missing, nothing to restore")

    print("2. Deleting OpenSearch index", index)
    deleted = delete_index(index)
    print("   Deleted" if deleted else "   Index does not exist, skip")

    print("3. Running ingest")
    sys.exit(run_ingest(docs_dir, index, delay_after_delete=30 if deleted else 0))


if __name__ == "__main__":
    main()
