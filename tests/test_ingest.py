"""Tests for ingest CLI."""

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ingest.ingest import run


@patch("ingest.ingest.upsert_chunks")
@patch("ingest.ingest.embed_texts")
@patch("ingest.ingest.chunk_text")
@patch("ingest.ingest.extract_text")
def test_run_calls_pipeline(mock_extract, mock_chunk, mock_embed, mock_upsert):
    """run() walks docs, extracts, chunks, embeds, upserts."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "doc.txt"
        path.write_text("Hello world")
        mock_extract.return_value = "Hello world"
        mock_chunk.return_value = [
            {"stable_id": "x", "doc_id": "doc", "chunk_id": "doc:0", "text": "Hello world", "source": "doc.txt"}
        ]
        mock_embed.return_value = [[0.1] * 512]
        run(docs_path=d, index="test-index", chunk_size=800, overlap=150, ingested_path=None)
    mock_extract.assert_called_once()
    mock_chunk.assert_called_once()
    mock_embed.assert_called_once_with(["Hello world"])
    mock_upsert.assert_called_once()
    chunks = mock_upsert.call_args[0][1]
    assert len(chunks) == 1
    assert chunks[0]["vector"] == [0.1] * 512


@patch("ingest.ingest.upsert_chunks")
@patch("ingest.ingest.embed_texts")
@patch("ingest.ingest.chunk_text")
@patch("ingest.ingest.extract_text")
def test_run_empty_docs_skips_upsert(mock_extract, mock_chunk, mock_embed, mock_upsert):
    """run() with no supported files does not call upsert."""
    with tempfile.TemporaryDirectory() as d:
        # Empty dir - no .txt/.md/.pdf
        run(docs_path=d, index="test-index", chunk_size=800, overlap=150, ingested_path=None)
    mock_upsert.assert_not_called()


@patch("ingest.ingest.upsert_chunks")
@patch("ingest.ingest.embed_texts")
@patch("ingest.ingest.chunk_text")
@patch("ingest.ingest.extract_text")
def test_run_skips_failed_extract(mock_extract, mock_chunk, mock_embed, mock_upsert):
    """run() skips files that fail extraction."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "doc.txt"
        path.write_text("x")
        mock_extract.side_effect = [ValueError("bad")]
        run(docs_path=d, index="test-index", chunk_size=800, overlap=150, ingested_path=None)
    mock_chunk.assert_not_called()
    mock_upsert.assert_not_called()


def test_run_invalid_docs_path_exits():
    """run() exits when docs path is not a directory."""
    with pytest.raises(SystemExit):
        run(docs_path="/nonexistent/path/xyz", index="test", chunk_size=800, overlap=150, ingested_path=None)


@patch("ingest.ingest.upsert_chunks")
@patch("ingest.ingest.embed_texts")
@patch("ingest.ingest.chunk_text")
@patch("ingest.ingest.extract_text")
def test_run_moves_to_ingested(mock_extract, mock_chunk, mock_embed, mock_upsert):
    """run() moves processed files to ingested/ after successful upsert."""
    mock_extract.return_value = "Hello world"
    mock_chunk.return_value = [
        {"stable_id": "x", "doc_id": "doc", "chunk_id": "doc:0", "text": "Hello world", "source": "doc.txt"}
    ]
    mock_embed.return_value = [[0.1] * 512]
    with tempfile.TemporaryDirectory() as d:
        docs_dir = Path(d) / "docs"
        docs_dir.mkdir()
        ingested_dir = Path(d) / "ingested"
        path = docs_dir / "doc.txt"
        path.write_text("Hello world")
        run(docs_path=str(docs_dir), index="test", chunk_size=800, overlap=150, ingested_path=str(ingested_dir))
        assert not path.exists()
        dest = ingested_dir / "doc.txt"
        assert dest.exists()
        assert dest.read_text() == "Hello world"
