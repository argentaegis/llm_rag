# API Tests for Minimal RAG Service

**Prerequisite:** Requires Step 0 (repo bootstrap) to be complete.

---

## Goal

Add pytest-based API tests for the current minimal FastAPI service. Establish a test pattern for endpoint coverage as the API grows.

## Current State

- No `tests/` directory exists
- [pyproject.toml](pyproject.toml) defines `testpaths = ["tests"]` and `pytest>=7.4.0` in dev deps
- API: single endpoint `GET /health` returning `{"status": "ok"}` (see [service/main.py](service/main.py))

---

## Files to Create/Edit

| File | Purpose |
|------|---------|
| [pyproject.toml](pyproject.toml) | Add `httpx>=0.27.0` to dev dependencies (TestClient uses HTTPX) |
| [tests/test_health.py](tests/test_health.py) | Tests for `GET /health` |
| [tests/conftest.py](tests/conftest.py) | Optional: shared client fixture for reuse |

---

## tests/test_health.py

```python
from fastapi.testclient import TestClient

from service.main import app

client = TestClient(app)


def test_health_returns_200():
    response = client.get("/health")
    assert response.status_code == 200


def test_health_returns_ok_status():
    response = client.get("/health")
    assert response.json() == {"status": "ok"}
```

## tests/conftest.py (optional)

Shared client fixture for reuse as endpoints grow:

```python
import pytest
from fastapi.testclient import TestClient

from service.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
```

If added, update test_health.py to use `def test_health_returns_200(client):` and `client.get(...)`.

---

## Dependency Addition

Add to `[project.optional-dependencies]` dev in pyproject.toml:

```toml
"httpx>=0.27.0",
```

---

## Acceptance Criteria

- `pip install -e ".[dev]"` installs pytest and httpx
- `pytest` discovers and runs tests in `tests/`
- Both `test_health_returns_200` and `test_health_returns_ok_status` pass

---

## Scope

Only the current API (GET /health) is covered. Future steps (schemas, bandit, RAG) will add their own tests per the planning docs.
