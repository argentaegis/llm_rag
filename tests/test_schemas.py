"""Tests for Pydantic schema validation."""

import pytest
from pydantic import ValidationError

from service.schemas import ChatRequest, FeedbackRequest, FeedbackResponse


def test_chat_request_valid():
    """ChatRequest accepts minimal valid input."""
    req = ChatRequest(session_id="s1", question="q")
    assert req.session_id == "s1"
    assert req.question == "q"
    assert req.max_tokens == 512
    assert req.temperature == 0.2


def test_feedback_request_valid():
    """FeedbackRequest accepts reward 0 or 1."""
    assert FeedbackRequest(request_id="x", reward=1).reward == 1
    assert FeedbackRequest(request_id="x", reward=0).reward == 0


def test_feedback_request_reject_invalid_reward():
    """FeedbackRequest rejects reward values other than 0 or 1."""
    with pytest.raises(ValidationError):
        FeedbackRequest(request_id="x", reward=2)
    with pytest.raises(ValidationError):
        FeedbackRequest(request_id="x", reward=-1)
