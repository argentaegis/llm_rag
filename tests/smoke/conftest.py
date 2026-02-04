"""Fixtures for smoke tests."""

import os

import httpx
import pytest


@pytest.fixture(scope="module")
def service_url() -> str:
    """Base URL for the RAG service."""
    return os.environ.get("SERVICE_URL", "http://localhost:8000")


def require_reachable(service_url: str) -> None:
    """Fail test if service is not reachable."""
    try:
        resp = httpx.get(f"{service_url.rstrip('/')}/health", timeout=2.0)
        resp.raise_for_status()
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
        pytest.fail(f"Service unavailable at {service_url}: {e}", pytrace=False)


def require_full_rag_service(service_url: str) -> None:
    """Fail test if full RAG service is not running (e.g. only minimal /health stub).

    Checks /ready - full RAG service has this route (200 or 503). Minimal stubs return 404.
    """
    require_reachable(service_url)
    try:
        resp = httpx.get(f"{service_url.rstrip('/')}/ready", timeout=2.0)
        if resp.status_code == 404:
            pytest.fail(
                "Full RAG service unavailable (GET /ready returned 404). "
                "Start with: docker run -p 8000:8000 --env-file .env rag-service",
                pytrace=False,
            )
    except (httpx.ConnectError, httpx.TimeoutException) as e:
        pytest.fail(f"Service unavailable at {service_url}: {e}", pytrace=False)
