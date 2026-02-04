"""Tests for POST /feedback endpoint."""

from unittest.mock import patch

import pytest


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from service.main import app
    with TestClient(app) as c:
        yield c


def test_feedback_returns_ok(client):
    """POST /feedback updates stats and returns ok: true."""
    with patch("service.main.get_interaction", return_value={"request_id": "r1", "arm_id": "A"}):
        with patch("service.main.set_interaction_reward"):
            with patch("service.main.update_arm"):
                resp = client.post(
                    "/feedback",
                    json={"request_id": "r1", "reward": 1},
                )
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


def test_feedback_404_when_interaction_not_found(client):
    """POST /feedback returns 404 when request_id not found."""
    with patch("service.main.get_interaction", return_value=None):
        resp = client.post(
            "/feedback",
            json={"request_id": "unknown-id", "reward": 0},
        )
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_feedback_updates_arm_and_reward(client):
    """POST /feedback calls set_interaction_reward and update_arm with correct args."""
    with patch("service.main.get_interaction", return_value={"request_id": "r2", "arm_id": "C"}):
        with patch("service.main.set_interaction_reward") as mock_set:
            with patch("service.main.update_arm") as mock_update:
                client.post("/feedback", json={"request_id": "r2", "reward": 0})
    mock_set.assert_called_once_with("r2", 0)
    mock_update.assert_called_once_with("C", 0)
