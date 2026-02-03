"""Tests for GET /health endpoint."""


def test_health_returns_200(client):
    """Health endpoint returns HTTP 200."""
    response = client.get("/health")
    assert response.status_code == 200


def test_health_returns_ok_status(client):
    """Health endpoint returns expected JSON body."""
    response = client.get("/health")
    assert response.json() == {"status": "ok"}
