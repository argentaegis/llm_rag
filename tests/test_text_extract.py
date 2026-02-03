"""Tests for text extraction."""

import tempfile
from pathlib import Path

import pytest

from ingest.text_extract import SUPPORTED, extract_text


def test_extract_txt():
    """Extract text from .txt file."""
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        f.write(b"Hello world\nLine 2")
        path = Path(f.name)
    try:
        assert extract_text(path) == "Hello world\nLine 2"
    finally:
        path.unlink()


def test_extract_md():
    """Extract text from .md file."""
    with tempfile.NamedTemporaryFile(suffix=".md", delete=False, mode="w", encoding="utf-8") as f:
        f.write("# Title\n\nParagraph text")
        path = Path(f.name)
    try:
        assert "Title" in extract_text(path) and "Paragraph" in extract_text(path)
    finally:
        path.unlink()


def test_extract_pdf():
    """Extract text from .pdf file."""
    from pypdf import PdfWriter
    import io

    w = PdfWriter()
    w.add_blank_page(612, 792)
    buf = io.BytesIO()
    w.write(buf)
    buf.seek(0)
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(buf.read())
        path = Path(f.name)
    try:
        result = extract_text(path)
        assert isinstance(result, str)
    finally:
        path.unlink()


def test_unsupported_extension_raises():
    """Unsupported format raises ValueError."""
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        path = Path(f.name)
    try:
        with pytest.raises(ValueError, match="Unsupported format"):
            extract_text(path)
    finally:
        path.unlink()


def test_supported_extensions():
    """SUPPORTED includes expected extensions."""
    assert ".txt" in SUPPORTED
    assert ".md" in SUPPORTED
    assert ".pdf" in SUPPORTED
