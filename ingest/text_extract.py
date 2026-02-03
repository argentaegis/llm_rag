"""Extract text from .txt, .md, and .pdf files."""

import json
from pathlib import Path

SUPPORTED = {".txt", ".md", ".pdf"}


def extract_text(path: Path) -> str:
    """Extract text from .txt, .md, or .pdf. Raises ValueError for unsupported format."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Unsupported format: {suffix} (supported: {sorted(SUPPORTED)})")
    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="replace")
    # .pdf
    from pypdf import PdfReader

    reader = PdfReader(path)
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)
