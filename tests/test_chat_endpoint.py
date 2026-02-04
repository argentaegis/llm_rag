"""Tests for POST /chat endpoint."""

from unittest.mock import patch

import pytest


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from service.main import app
    with TestClient(app) as c:
        yield c


def test_chat_returns_response_with_request_id_citations_arm(client):
    """POST /chat returns ChatResponse with request_id, answer, citations, arm_id, latency_ms."""
    with patch("service.main.get_arm_stats", return_value={"A": {"wins": 0, "losses": 0}, "B": {"wins": 0, "losses": 0}, "C": {"wins": 0, "losses": 0}, "D": {"wins": 0, "losses": 0}}):
        with patch("service.main.select_arm", return_value="A"):
            with patch("service.main.rag_answer", return_value={
                "answer": "The answer is forty-two.",
                "citations": [{"doc_id": "doc1", "chunk_id": "0", "snippet": "forty-two"}],
                "retrieval_info": {"top_k": 4, "scores": [0.9, 0.8]},
            }):
                with patch("service.main.create_interaction"):
                    resp = client.post(
                        "/chat",
                        json={"session_id": "s1", "question": "What is the answer?"},
                    )
    assert resp.status_code == 200
    data = resp.json()
    assert "request_id" in data
    assert len(data["request_id"]) == 36  # UUID4 format
    assert data["answer"] == "The answer is forty-two."
    assert len(data["citations"]) == 1
    assert data["citations"][0]["doc_id"] == "doc1"
    assert data["arm_id"] == "A"
    assert data["retrieval"]["top_k"] == 4
    assert data["retrieval"]["scores"] == [0.9, 0.8]
    assert "latency_ms" in data
    assert isinstance(data["latency_ms"], int)


def test_chat_calls_create_interaction(client):
    """POST /chat writes interaction record via create_interaction."""
    with patch("service.main.get_arm_stats", return_value={"A": {"wins": 0, "losses": 0}, "B": {"wins": 0, "losses": 0}, "C": {"wins": 0, "losses": 0}, "D": {"wins": 0, "losses": 0}}):
        with patch("service.main.select_arm", return_value="B"):
            with patch("service.main.rag_answer", return_value={
                "answer": "Hi",
                "citations": [{"doc_id": "d1", "chunk_id": "c1", "snippet": "s1"}],
                "retrieval_info": {"top_k": 4, "scores": [0.7]},
            }):
                with patch("service.main.create_interaction") as mock_create:
                    resp = client.post(
                        "/chat",
                        json={"session_id": "sess", "question": "Q?"},
                    )
    assert resp.status_code == 200
    mock_create.assert_called_once()
    call_kw = mock_create.call_args[1]
    assert call_kw["session_id"] == "sess"
    assert call_kw["question"] == "Q?"
    assert call_kw["arm_id"] == "B"
    assert call_kw["retrieved"] == [{"doc_id": "d1", "chunk_id": "c1", "score": 0.7}]
    assert "request_id" in call_kw
    assert "latency_ms" in call_kw


def test_chat_passes_max_tokens_temperature(client):
    """POST /chat passes max_tokens and temperature to rag_answer."""
    with patch("service.main.get_arm_stats", return_value={"A": {"wins": 0, "losses": 0}, "B": {"wins": 0, "losses": 0}, "C": {"wins": 0, "losses": 0}, "D": {"wins": 0, "losses": 0}}):
        with patch("service.main.select_arm", return_value="A"):
            with patch("service.main.rag_answer") as mock_rag:
                mock_rag.return_value = {"answer": "x", "citations": [], "retrieval_info": {"top_k": 4, "scores": None}}
                with patch("service.main.create_interaction"):
                    client.post(
                        "/chat",
                        json={"session_id": "s", "question": "Q", "max_tokens": 100, "temperature": 0.5},
                    )
    mock_rag.assert_called_once()
    assert mock_rag.call_args[1]["max_tokens"] == 100
    assert mock_rag.call_args[1]["temperature"] == 0.5


def test_chat_uses_default_temperature_when_not_sent(client):
    """POST /chat without temperature uses default 0.2."""
    with patch("service.main.get_arm_stats", return_value={"A": {"wins": 0, "losses": 0}, "B": {"wins": 0, "losses": 0}, "C": {"wins": 0, "losses": 0}, "D": {"wins": 0, "losses": 0}}):
        with patch("service.main.select_arm", return_value="A"):
            with patch("service.main.rag_answer") as mock_rag:
                mock_rag.return_value = {"answer": "x", "citations": [], "retrieval_info": {"top_k": 4, "scores": None}}
                with patch("service.main.create_interaction"):
                    client.post("/chat", json={"session_id": "s", "question": "Q"})
    mock_rag.assert_called_once()
    assert mock_rag.call_args[1]["temperature"] == 0.2
