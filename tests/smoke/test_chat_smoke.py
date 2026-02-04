"""Smoke tests for POST /chat."""

import re

import httpx
import pytest

pytestmark = pytest.mark.smoke

UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def test_chat_returns_valid_response(service_url: str) -> None:
    """POST /chat returns 200 with required keys and valid shape."""
    from tests.smoke.conftest import require_full_rag_service

    require_full_rag_service(service_url)
    base = service_url.rstrip("/")
    resp = httpx.post(
        f"{base}/chat",
        json={"session_id": "smoke", "question": "test"},
        timeout=60.0,
    )
    assert resp.status_code == 200
    data = resp.json()
    required = ["request_id", "answer", "arm_id", "citations", "retrieval", "latency_ms"]
    for key in required:
        assert key in data, f"Missing key: {key}"
    assert data["arm_id"] in ("A", "B", "C", "D")
    assert UUID_PATTERN.match(data["request_id"]), f"Invalid request_id: {data['request_id']}"
    assert isinstance(data["citations"], list)
    assert "top_k" in data["retrieval"]
    assert isinstance(data["latency_ms"], int)
