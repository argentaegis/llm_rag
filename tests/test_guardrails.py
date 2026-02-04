"""Tests for service.guardrails."""

from unittest.mock import patch

import pytest

from service.guardrails import REFUSAL_MESSAGE, should_refuse, truncate_answer, truncate_question


def test_should_refuse_empty():
    """should_refuse returns True when chunks is empty."""
    assert should_refuse([]) is True


def test_should_refuse_below_threshold():
    """should_refuse returns True when max score is below threshold."""
    chunks = [{"doc_id": "d1", "chunk_id": "0", "text": "x", "score": 0.2}]
    assert should_refuse(chunks, threshold=0.5) is True


def test_should_not_refuse_above_threshold():
    """should_refuse returns False when max score is above threshold."""
    chunks = [{"doc_id": "d1", "chunk_id": "0", "text": "x", "score": 0.9}]
    assert should_refuse(chunks, threshold=0.5) is False


def test_should_not_refuse_at_exact_threshold():
    """should_refuse returns False when max score equals threshold (0.4 is accepted)."""
    chunks = [{"doc_id": "d1", "chunk_id": "0", "text": "x", "score": 0.4}]
    assert should_refuse(chunks, threshold=0.4) is False


def test_truncate_question_no_truncation():
    """truncate_question returns unchanged when under limit."""
    q = "Short question"
    assert truncate_question(q, max_chars=100) == q


def test_truncate_question_truncates():
    """truncate_question truncates when over limit."""
    q = "A" * 50
    result = truncate_question(q, max_chars=20)
    assert len(result) == 20
    assert result == "A" * 20


def test_truncate_answer_no_truncation():
    """truncate_answer returns unchanged when under limit."""
    a = "Short answer"
    assert truncate_answer(a, max_chars=100) == a


def test_truncate_answer_truncates():
    """truncate_answer truncates when over limit."""
    a = "B" * 100
    result = truncate_answer(a, max_chars=30)
    assert len(result) == 30
    assert result == "B" * 30


def test_refusal_message_constant():
    """REFUSAL_MESSAGE is the expected string."""
    assert REFUSAL_MESSAGE == "Insufficient evidence in the documents."
