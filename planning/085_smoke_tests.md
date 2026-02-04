# Smoke / Operational Tests

**Prerequisite:** Step 80 (FastAPI endpoints). Service must be runnable (Docker or uvicorn).

---

## Goal

Verify the deployed or locally running RAG service responds correctly to real HTTP requests. These tests hit a live server; they complement unit tests (which mock dependencies) by validating the full stack.

---

## Infrastructure / Terraform / Env Requirements

| Category | Requirement |
|----------|-------------|
| **Terraform** | None. Smoke tests hit an already-provisioned service. |
| **Service** | Server must be running (e.g. `docker run -p 8000:8000 rag-service` or `uvicorn service.main:app --port 8000`). |
| **Env vars** | `SERVICE_URL` (optional, default `http://localhost:8000`) for test target. |
| **AWS** | Full smoke flow (chat + feedback) requires AWS configured (.env with Bedrock, OpenSearch, DynamoDB); health-only tests do not. |

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| Test location | `tests/smoke/` directory; separate from unit tests. |
| Runner | pytest with `httpx` for HTTP requests. |
| Marker | `@pytest.mark.smoke` — opt-in via `pytest -m smoke`; excluded from default `pytest` run. |
| Unreachable service | Skip smoke tests if SERVICE_URL is not reachable (e.g. connection refused). |
| Health-only vs full | Health tests require no AWS; chat/feedback tests require AWS and populated index. Tier tests so health can run first. |
| CI usage | Smoke tests run in CI only when service is started (e.g. Docker Compose) or against a staging URL. |

---

## Test Tiers

| Tier | Tests | AWS Required |
|------|-------|--------------|
| 1 | GET /health returns 200 and `{"status":"ok"}` | No |
| 2 | POST /chat returns 200, valid JSON, required keys (request_id, answer, arm_id, citations, latency_ms) | Yes |
| 3 | POST /feedback with request_id from chat returns 200 and `{"ok":true}` | Yes |
| 4 | POST /feedback with unknown request_id returns 404 | Yes (or can use fake ID; 404 does not need prior chat) |

---

## Files to Create / Modify

| Action | File | Purpose |
|--------|------|---------|
| Create | `tests/smoke/__init__.py` | Package marker (empty or `"""Smoke tests for RAG service."""`) |
| Create | `tests/smoke/conftest.py` | `service_url` fixture from `SERVICE_URL` env, `skip_if_unreachable` helper |
| Create | `tests/smoke/test_health.py` | Health endpoint smoke test |
| Create | `tests/smoke/test_chat_smoke.py` | Chat endpoint smoke test (response shape; optional full flow) |
| Create | `tests/smoke/test_feedback_smoke.py` | Feedback endpoint smoke test (404 case; full flow with chat) |
| Modify | `pyproject.toml` | Register `smoke` marker; optionally add `httpx` if not present |
| Modify | `planning/000_rag_service_skeleton.md` | Add `85_` to naming convention |

---

## Execution Plan (Detailed)

### 1. Add pytest marker and httpx

In `pyproject.toml` under `[tool.pytest.ini_options]`:

```toml
markers = [
    "smoke: smoke tests that hit a running service (run with pytest -m smoke)",
]
```

Add `httpx` to dependencies if not present (FastAPI/Starlette typically include it; check `pyproject.toml`).

### 2. Create tests/smoke/conftest.py

- `service_url` fixture: read from `os.environ.get("SERVICE_URL", "http://localhost:8000")`
- `skip_if_unreachable(service_url)` helper: try `httpx.get(service_url + "/health", timeout=2)`; if connection error, `pytest.skip("Service not reachable at ...")`
- Apply `@pytest.mark.smoke` to smoke test modules or individual tests

### 3. tests/smoke/test_health.py

- `test_health_returns_ok`: GET /health, assert status 200, JSON `{"status":"ok"}`
- Skip if service unreachable
- No AWS required

### 4. tests/smoke/test_chat_smoke.py

- `test_chat_returns_valid_response`: POST /chat with `{"session_id":"smoke","question":"test"}`. Assert 200, JSON has keys: request_id, answer, arm_id, citations, retrieval, latency_ms. Assert arm_id in A/B/C/D, request_id is UUID-like.
- Skip if unreachable
- Note: May get "Insufficient evidence" if index empty; that is still a valid 200 response shape.

### 5. tests/smoke/test_feedback_smoke.py

- `test_feedback_404_for_unknown_request_id`: POST /feedback with fake request_id. Assert 404 and "not found" in detail. No prior chat needed.
- `test_feedback_full_flow`: POST /chat, extract request_id, POST /feedback with reward 1. Assert 200 and `{"ok":true}`. Skip if chat fails (e.g. AWS not configured).

### 6. Update 000_ planning convention

Add `85_` – Smoke / operational tests to naming list.

### 7. Document in README

Add to `service/README_service.md` (or tools/README):

```markdown
## Smoke tests

Requires the service to be running. Run with:

  pytest tests/smoke/ -m smoke -v

Or: SERVICE_URL=http://localhost:8000 pytest tests/smoke/ -m smoke -v
```

---

## Acceptance Criteria

- [x] `pytest` (default) does NOT run smoke tests (marker excludes them unless `-m smoke`).
- [ ] `pytest tests/smoke/ -m smoke -v` runs smoke tests when service is reachable.
- [ ] Smoke tests skip gracefully when service is not reachable (no failure, no hang).
- [ ] Health smoke test passes when server is running.
- [ ] Chat smoke test asserts response shape (request_id, answer, arm_id, citations, etc.).
- [ ] Feedback 404 smoke test passes (no AWS needed for that case).
- [ ] Full flow (chat → feedback) smoke test passes when AWS and index are configured.
- [ ] **Project builds:** `docker build -f service/Dockerfile -t rag-service .` succeeds.
- [ ] **Unit tests pass:** `pytest` (without smoke) passes.

---

## Integration Notes

- Smoke tests mirror the curl commands in `service/README_service.md`; they automate that verification.
- CI: Run `docker run -d ... rag-service && sleep 3 && pytest tests/smoke/ -m smoke` then stop container.
- Optional: Add `tools/run_smoke.sh` wrapper that starts server, runs smoke, stops server.
