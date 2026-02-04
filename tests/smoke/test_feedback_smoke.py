"""Smoke tests for POST /feedback."""

import httpx
import pytest

pytestmark = pytest.mark.smoke


def test_feedback_404_for_unknown_request_id(service_url: str) -> None:
    """POST /feedback with unknown request_id returns 404."""
    from tests.smoke.conftest import require_full_rag_service

    require_full_rag_service(service_url)
    base = service_url.rstrip("/")
    resp = httpx.post(
        f"{base}/feedback",
        json={"request_id": "00000000-0000-0000-0000-000000000000", "reward": 1},
        timeout=5.0,
    )
    assert resp.status_code == 404
    data = resp.json()
    assert "detail" in data
    assert "not found" in data["detail"].lower()


def test_feedback_full_flow(service_url: str) -> None:
    """POST /chat then POST /feedback returns 200 and {\"ok\":true}."""
    from tests.smoke.conftest import require_full_rag_service

    require_full_rag_service(service_url)
    base = service_url.rstrip("/")

    chat_resp = httpx.post(
        f"{base}/chat",
        json={"session_id": "smoke", "question": "test"},
        timeout=60.0,
    )
    assert chat_resp.status_code == 200, f"Chat failed: {chat_resp.text}"
    chat_data = chat_resp.json()
    request_id = chat_data["request_id"]

    fb_resp = httpx.post(
        f"{base}/feedback",
        json={"request_id": request_id, "reward": 1},
        timeout=5.0,
    )
    assert fb_resp.status_code == 200
    assert fb_resp.json() == {"ok": True}
