"""Tests for service.rag."""

from unittest.mock import patch

import pytest

from service.guardrails import REFUSAL_MESSAGE
from service.rag import rag_answer, retrieve


@pytest.fixture
def mock_retrieve_has_results():
    """Fixture that mocks retrieve to return sample chunks."""
    chunks = [
        {"doc_id": "doc1", "chunk_id": "0", "text": "Answer is forty-two.", "score": 0.9},
        {"doc_id": "doc1", "chunk_id": "1", "text": "More context here.", "score": 0.8},
    ]
    with patch("service.rag.retrieve", return_value=chunks):
        yield chunks


@pytest.fixture
def mock_retrieve_empty():
    """Fixture that mocks retrieve to return empty list."""
    with patch("service.rag.retrieve", return_value=[]):
        yield


@pytest.fixture
def mock_retrieve_low_scores():
    """Fixture that mocks retrieve to return chunks with scores below threshold."""
    chunks = [
        {"doc_id": "d1", "chunk_id": "0", "text": "Weak match.", "score": 0.2},
    ]
    with patch("service.rag.retrieve", return_value=chunks):
        yield chunks


def test_rag_answer_returns_answer_and_citations(mock_retrieve_has_results):
    """rag_answer returns answer, citations, and retrieval_info when retrieval succeeds."""
    with patch("service.rag.generate", return_value="The answer is forty-two."):
        result = rag_answer("What is the answer?", {"top_k": 4, "prompt_variant": "A"})

    assert result["answer"] == "The answer is forty-two."
    assert len(result["citations"]) == 2
    assert result["citations"][0]["doc_id"] == "doc1"
    assert result["citations"][0]["chunk_id"] == "0"
    assert "forty-two" in result["citations"][0]["snippet"]
    assert result["retrieval_info"]["top_k"] == 4
    assert result["retrieval_info"]["scores"] == [0.9, 0.8]


def test_rag_answer_refuses_when_empty(mock_retrieve_empty):
    """rag_answer refuses when no chunks retrieved."""
    result = rag_answer("Any question?", {"top_k": 4, "prompt_variant": "A"})

    assert result["answer"] == REFUSAL_MESSAGE
    assert result["citations"] == []
    assert result["retrieval_info"]["scores"] is None


def test_rag_answer_refuses_when_scores_below_threshold(mock_retrieve_low_scores):
    """rag_answer refuses when max score is below similarity_threshold."""
    with patch("service.guardrails.settings") as mock_settings:
        mock_settings.similarity_threshold = 0.5
        mock_settings.max_question_chars = 2000
        mock_settings.max_answer_chars = 10000
        result = rag_answer("Any question?", {"top_k": 4, "prompt_variant": "A"})

    assert result["answer"] == REFUSAL_MESSAGE
    assert result["citations"] == []
    assert result["retrieval_info"]["scores"] == [0.2]


def test_rag_answer_truncates_snippet_to_200_chars():
    """Citation snippet is truncated to 200 characters."""
    long_text = "A" * 300
    with patch("service.rag.retrieve", return_value=[
        {"doc_id": "d1", "chunk_id": "0", "text": long_text, "score": 0.9},
    ]):
        with patch("service.rag.generate", return_value="Answer"):
            result = rag_answer("Q?", {"top_k": 4, "prompt_variant": "A"})

    assert len(result["citations"][0]["snippet"]) == 200
    assert result["citations"][0]["snippet"] == "A" * 200


def test_rag_answer_passes_default_temperature_to_generate():
    """rag_answer calls generate with temperature=0.2 when not specified."""
    with patch("service.rag.retrieve", return_value=[
        {"doc_id": "d1", "chunk_id": "0", "text": "Context.", "score": 0.9},
    ]):
        with patch("service.rag.generate") as mock_generate:
            mock_generate.return_value = "Answer"
            rag_answer("Q?", {"top_k": 4, "prompt_variant": "A"})
    mock_generate.assert_called_once()
    assert mock_generate.call_args[1]["temperature"] == 0.2


def test_retrieve_returns_empty_for_empty_question():
    """retrieve returns empty list for empty question (no embed/knn call)."""
    result = retrieve("", top_k=4)
    assert result == []


def test_retrieve_calls_embed_and_knn():
    """retrieve calls embed_texts and knn_search with correct args."""
    with patch("service.rag.embed_texts", return_value=[[0.1] * 512]) as mock_embed:
        with patch("service.rag.knn_search", return_value=[]) as mock_knn:
            retrieve("What is X?", top_k=8, index="my-index")

    mock_embed.assert_called_once_with(["What is X?"])
    mock_knn.assert_called_once_with("my-index", [0.1] * 512, 8)
