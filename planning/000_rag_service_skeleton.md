# RAG Service Skeleton: Repo Bootstrap

## Why These Steps First?

**Lay the foundation before logic.** A clean, runnable skeleton gives every subsequent module a stable base. If we built bandit or RAG logic first, we'd constantly refactor when tooling or structure changes. Doing bootstrap upfront avoids that churn.

**Production-style from day one.** Small modules, explicit types, and a passing Docker build set the bar for the rest of the project.

---

## Step 0: Repo Bootstrap

**Goal:** A runnable, containerized FastAPI app with minimal `/health` and placeholders for AWS/Bedrock/OpenSearch/DynamoDB.

### Files to Create

| File | Purpose |
|------|---------|
| [pyproject.toml](pyproject.toml) | Modern Python packaging, deps (fastapi, uvicorn, pydantic, boto3, opensearch-py), dev deps (pytest, ruff) |
| [.env.example](.env.example) | Placeholders for AWS_REGION, BEDROCK_MODEL_ID, BEDROCK_EMBED_MODEL_ID, OPENSEARCH_ENDPOINT, DDB_STATS_TABLE, DDB_INTERACTIONS_TABLE, LOG_LEVEL |
| [.gitignore](.gitignore) | `.env`, `__pycache__/`, `.venv/`, `*.pyc`, `.pytest_cache/`, `docs/` (or keep docs, per your choice) |
| [service/Dockerfile](service/Dockerfile) | Python 3.12+ base, install deps, copy service code, run uvicorn on port 8000 |
| [service/main.py](service/main.py) | FastAPI app with `GET /health` returning `{"status": "ok"}` |
| [service/README_service.md](service/README_service.md) | Quick run: `docker build -t rag-service . && docker run -p 8000:8000 rag-service` |

### Structure After Step 0

```
LLM_RAG/
├── pyproject.toml
├── .env.example
├── .gitignore
├── common/               # shared config and clients (config, opensearch_client)
├── docs/                 # (existing, input documents)
├── planning/
├── service/
    ├── Dockerfile
    ├── main.py
    └── README_service.md
```

### Acceptance Criteria

- `docker build -t rag-service service/` succeeds (or `docker build -t rag-service .` from repo root if Dockerfile context includes pyproject)
- `docker run -p 8000:8000 rag-service` starts
- `curl http://localhost:8000/health` returns `{"status":"ok"}`

### Reasoning

- **pyproject.toml over requirements.txt:** Editable installs, clearer dependency groups, tool config (ruff, pytest) in one place. Aligns with Python 3.14+ and production style.
- **Dockerfile in service/:** Keeps build context scoped; later you can add `ingest/` as a separate image if needed.
- **Minimal /health:** Proves the stack works and gives ECS/load balancers a readiness check.

---

## Recommended Order

- **Step 0 first:** Repo bootstrap, Docker, minimal `/health`. Confirms tooling and runtime. Next: [010_schemas_and_config.md](010_schemas_and_config.md) (config + schemas).

---

## Planning File Naming Convention

Use numeric prefixes for planning documents in this folder:
- `000_` – Repo bootstrap (this document)
- `001_` – API tests
- `010_` – Shared schemas and config
- `015_` – Terraform infra (DynamoDB tables)
- `016_` – Terraform apply and verify
- `020_` – Bandit + DynamoDB (requires 015_)
- `030_` – OpenSearch vector client
- `040_` – Chunking utilities + stable IDs
- `050_` – Ingest pipeline (docs → text → chunks → embeddings → upsert)
- `060_` – RAG core (retrieval + prompting + answer + citations)
- `070_` – Guardrails (refusal threshold + injection resistance; verification)
- `080_` – FastAPI endpoints (/chat, /feedback)
- `085_` – Smoke / operational tests
- `090_` – Interaction logging model (verification / optional answer_hash)
- `100_` – Offline evaluation harness
- `110_` – Minimal infra notes (enough for interview)
- `120_` – Component documentation (purpose, flow, rationale)
- etc.
