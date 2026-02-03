# Shared Schemas and Config

**Prerequisite:** Requires Step 0 (repo bootstrap) to be complete.

---

## Goal

Centralize environment config and request/response types so all modules import a single source of truth. No AWS calls at import time.

## Files to Create

| File | Purpose |
|------|---------|
| [common/config.py](common/config.py) | Pydantic Settings: read env vars, validate required ones (AWS_REGION, DDB tables, etc.), expose `Settings` singleton; shared by service and ingest |
| [service/schemas.py](service/schemas.py) | Pydantic models for ChatRequest, Citation, ChatResponse, FeedbackRequest, FeedbackResponse |

## config.py Design

```python
# Key pattern: pydantic-settings for env loading
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    aws_region: str = "us-east-1"
    bedrock_model_id: str
    bedrock_embed_model_id: str
    opensearch_endpoint: str = ""  # optional for local stub
    ddb_stats_table: str
    ddb_interactions_table: str
    log_level: str = "INFO"
    similarity_threshold: float = 0.5  # for guardrails later

    model_config = {"env_file": ".env", "extra": "ignore"}
```

- Required: `bedrock_model_id`, `bedrock_embed_model_id`, `ddb_stats_table`, `ddb_interactions_table`
- Sensible defaults for region, log_level, similarity_threshold
- `extra="ignore"` so extra env vars do not break validation

## schemas.py Design (from [llm_plan.md](llm_plan.md) and [jd_hints.md](jd_hints.md))

| Model | Fields |
|-------|--------|
| **ChatRequest** | `session_id`, `question`, `max_tokens?` (default 512), `temperature?` (default 0.3) |
| **Citation** | `doc_id`, `chunk_id`, `snippet` (short excerpt) |
| **ChatResponse** | `request_id`, `answer`, `citations[]`, `arm_id`, `retrieval` (top_k, scores?), `latency_ms` |
| **FeedbackRequest** | `request_id`, `reward` (Literal[0, 1]) |
| **FeedbackResponse** | `ok` (bool) |

Use `Literal[0, 1]` for reward to enforce 0/1 only. Make `RetrievalInfo` a nested model with `top_k` and optional `scores` list.

## Acceptance Criteria

- `from common.config import Settings` and `from service.schemas import ChatRequest, ChatResponse, ...` succeed
- Pydantic validation works: `ChatRequest(session_id="s1", question="q")` valid; `FeedbackRequest(request_id="x", reward=2)` raises
- App starts without calling Bedrock/DynamoDB (config only reads env; no boto clients at import)

## Reasoning

- **Config before schemas:** Config defines infra boundaries; schemas define API boundaries. Both are needed before implementing endpoints.
- **Strict schemas:** Explicit types catch bugs early and give FastAPI automatic validation and OpenAPI docs.
- **No AWS at import:** Config and schemas are pure; tests and local dev can run without credentials by mocking or using stub env.

---

## Dependency Addition

Add to pyproject.toml:

- `pydantic-settings` (for `BaseSettings` and env loading)
