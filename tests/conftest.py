"""Shared pytest fixtures for API tests."""

import os

# Set stub env before any common/service imports (needed for config validation)
for k, v in [
    ("BEDROCK_MODEL_ID", "stub"),
    ("BEDROCK_EMBED_MODEL_ID", "stub"),
    ("DDB_STATS_TABLE", "test-stats"),
    ("DDB_INTERACTIONS_TABLE", "test-interactions"),
]:
    os.environ.setdefault(k, v)

import pytest
from fastapi.testclient import TestClient

from service.main import app


@pytest.fixture
def client():
    """FastAPI TestClient for making requests against the app."""
    with TestClient(app) as c:
        yield c
