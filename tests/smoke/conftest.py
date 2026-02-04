"""Fixtures for smoke tests."""

import os

import httpx
import pytest


@pytest.fixture(scope="module")
def service_url() -> str:
    """Base URL for the RAG service."""
    return os.environ.get("SERVICE_URL", "http://localhost:8000")


def skip_if_unreachable(service_url: str) -> None:
    """Skip test if service is not reachable."""
    try:
        resp = httpx.get(f"{service_url.rstrip('/')}/health", timeout=2.0)
        resp.raise_for_status()
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
        pytest.skip(f"Service not reachable at {service_url}: {e}")
