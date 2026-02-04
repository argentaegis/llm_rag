"""Smoke tests for GET /health."""

import httpx
import pytest

pytestmark = pytest.mark.smoke


def test_health_returns_ok(service_url: str) -> None:
    """GET /health returns 200 and {\"status\":\"ok\"}."""
    from tests.smoke.conftest import skip_if_unreachable

    skip_if_unreachable(service_url)
    base = service_url.rstrip("/")
    resp = httpx.get(f"{base}/health", timeout=5.0)
    assert resp.status_code == 200
    data = resp.json()
    assert data == {"status": "ok"}
