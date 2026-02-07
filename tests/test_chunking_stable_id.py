"""Unit tests for stable_id generation in chunking."""

import pytest

from ingest.chunking import chunk_text


def test_stable_id_deterministic():
    """Same source + text yields same stable_id across runs."""
    source = "docs/foo.txt"
    text = "Same content every time"
    chunks = [chunk_text(text, "foo", source) for _ in range(10)]
    assert all(len(c) == 1 for c in chunks)
    ids = [c[0]["stable_id"] for c in chunks]
    assert len(set(ids)) == 1


def test_stable_id_changes_with_text():
    """Changing one char in text yields different stable_id."""
    a = chunk_text("Hello world", "d1", "s")
    b = chunk_text("Hello worlx", "d1", "s")
    assert a[0]["stable_id"] != b[0]["stable_id"]


def test_stable_id_changes_with_source():
    """Same text, different source yields different stable_id."""
    text = "Identical content"
    a = chunk_text(text, "d1", "docs/a.txt")
    b = chunk_text(text, "d1", "docs/b.txt")
    assert a[0]["stable_id"] != b[0]["stable_id"]


def test_stable_id_length():
    """stable_id is 32 hex chars."""
    chunks = chunk_text("x" * 100, "d1", "s")
    for c in chunks:
        assert len(c["stable_id"]) == 32
        assert all(ch in "0123456789abcdef" for ch in c["stable_id"])


def test_normalization_affects_hash():
    """CRLF and LF normalize to same stable_id."""
    a = chunk_text("a\r\nb", "d1", "s")
    b = chunk_text("a\nb", "d1", "s")
    assert a[0]["stable_id"] == b[0]["stable_id"]


def test_empty_text_normalization():
    """Text that normalizes to empty yields stable_id; length 32 and determinism."""
    text = "   \n  "  # normalizes to ""
    chunks = chunk_text(text, "d1", "s")
    assert len(chunks) == 1
    sid = chunks[0]["stable_id"]
    assert len(sid) == 32
    assert all(ch in "0123456789abcdef" for ch in sid)
    chunks2 = chunk_text(text, "d1", "s")
    assert chunks2[0]["stable_id"] == sid
