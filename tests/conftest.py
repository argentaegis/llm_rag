"""Shared pytest fixtures for API tests."""

import pytest
from fastapi.testclient import TestClient

from service.main import app


@pytest.fixture
def client():
    """FastAPI TestClient for making requests against the app."""
    with TestClient(app) as c:
        yield c
