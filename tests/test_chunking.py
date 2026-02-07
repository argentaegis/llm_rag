"""Tests for chunking utilities."""

import pytest

from ingest.chunking import chunk_text


def test_empty_text_returns_empty_list():
    """Empty text returns empty list."""
    assert chunk_text("", "d1", "s") == []
    assert chunk_text("", "x", "y", chunk_size=800, overlap=150) == []


def test_short_text_single_chunk():
    """Text shorter than chunk_size returns single chunk with chunk_id d1:0."""
    text = "Hello world"
    chunks = chunk_text(text, "d1", "doc1.txt")
    assert len(chunks) == 1
    assert chunks[0]["chunk_id"] == "d1:0"
    assert chunks[0]["text"] == text
    assert chunks[0]["doc_id"] == "d1"
    assert chunks[0]["source"] == "doc1.txt"
    assert len(chunks[0]["stable_id"]) == 32  # SHA256 hex truncated


def test_stability():
    """Same input produces same id and chunk_id on repeated calls."""
    text = "Stable content for testing"
    a = chunk_text(text, "doc1", "src")
    b = chunk_text(text, "doc1", "src")
    assert a == b
    assert a[0]["stable_id"] == b[0]["stable_id"]
    assert a[0]["chunk_id"] == b[0]["chunk_id"]


def test_overlap_boundary():
    """Adjacent chunks share overlap chars at boundary."""
    chunk_size = 100
    overlap = 20
    text = "a" * 200  # 200 chars -> multiple chunks
    chunks = chunk_text(text, "d1", "s", chunk_size=chunk_size, overlap=overlap)
    assert len(chunks) >= 2
    for i in range(len(chunks) - 1):
        curr_tail = chunks[i]["text"][-overlap:]
        next_head = chunks[i + 1]["text"][:overlap]
        assert curr_tail == next_head, f"Chunk {i} tail should match chunk {i+1} head"


def test_chunk_id_format():
    """All chunk_ids match {doc_id}:{i}."""
    text = "x" * 2000
    chunks = chunk_text(text, "mydoc", "src", chunk_size=400, overlap=50)
    for i, c in enumerate(chunks):
        assert c["chunk_id"] == f"mydoc:{i}"


def test_schema_fields():
    """Each chunk has stable_id, doc_id, chunk_id, text, source."""
    chunks = chunk_text("hello", "d1", "s")
    assert len(chunks) == 1
    c = chunks[0]
    assert "stable_id" in c
    assert "doc_id" in c
    assert "chunk_id" in c
    assert "text" in c
    assert "source" in c
    assert set(c.keys()) == {"stable_id", "doc_id", "chunk_id", "text", "source"}


def test_overlap_clamped():
    """overlap >= chunk_size is clamped; no crash."""
    text = "a" * 1500
    chunks = chunk_text(text, "d1", "s", chunk_size=800, overlap=900)
    assert len(chunks) >= 1
    for c in chunks:
        assert "stable_id" in c and "chunk_id" in c and "text" in c
