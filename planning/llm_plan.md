# Project 1 Companion: Cursor Build Plan (promptable tasks + file-by-file checklist)

Use this doc as a stepwise plan you can paste into Cursor. Each task includes:
- goal
- files to create/edit
- acceptance checks
- a suggested Cursor prompt

Assumptions (edit if needed):
- Runtime: ECS Fargate
- Vector store: OpenSearch Serverless vector index
- Storage for raw docs: local `docs/` for dev, optional S3 later
- DynamoDB tables: `rag_bandit_stats`, `rag_interactions`
- Python 3.14+, FastAPI, boto3, opensearch-py

---

## 0) Repo bootstrap

### Goal
Create a clean repo skeleton, Python tooling, and Dockerfile for the service.

### Files
- `pyproject.toml` (or `requirements.txt`)
- `.env.example`
- `.gitignore`
- `service/Dockerfile`
- `service/README_service.md` (quick run notes)

### Acceptance checks
- `docker build` succeeds
- `docker run` starts and serves `/health` (stub ok)

### Cursor prompt
"Create a Python FastAPI project skeleton with Docker support. Use a `service/` folder. Include:
- Dockerfile that installs deps and runs uvicorn
- `.env.example` with placeholders for AWS/Bedrock/OpenSearch/DynamoDB
- minimal `/health` endpoint
Use clean, production-style structure."

---

## 1) Define shared schemas and config

### Goal
Centralize environment config and request/response types.

### Files
- `service/schemas.py`
- `service/config.py`

### Acceptance checks
- Pydantic models validate
- app imports succeed without running AWS calls

### Cursor prompt
"Add `service/config.py` and `service/schemas.py`.
- `config.py`: reads env vars, validates required ones, exposes a `Settings` object.
- `schemas.py`: define Pydantic models for:
  - ChatRequest(session_id, question, max_tokens?, temperature?)
  - Citation(doc_id, chunk_id, snippet)
  - ChatResponse(request_id, answer, citations[], arm_id, retrieval{top_k, scores?}, latency_ms)
  - FeedbackRequest(request_id, reward: int 0/1)
  - FeedbackResponse(ok: bool)
Keep models strict and explicit."

---

## 2) Implement bandit selection + stats persistence (DynamoDB)

### Goal
Thompson Sampling across 4 arms with persistent win/loss counts.

### Files
- `service/bandit.py`
- `service/storage_ddb.py` (or `service/ddb.py`)

### Acceptance checks
- unit test can:
  - initialize arms if missing
  - choose an arm
  - update win/loss
- no AWS credentials needed for tests (mock boto3)

### Cursor prompt
"Implement Thompson Sampling bandit in `service/bandit.py` and DynamoDB access in `service/storage_ddb.py`.
Requirements:
- Arms are fixed 4 configs: A(top_k=4,prompt=A), B(4,B), C(8,A), D(8,B).
- `select_arm(stats)` samples Beta(1+wins,1+losses) per arm and picks argmax.
- `get_arm_stats()` and `update_arm(arm_id, reward)` using DynamoDB table `DDB_STATS_TABLE`.
- If an arm record doesn't exist, create it with wins=0, losses=0.
Add simple unit tests with mocks for the selection logic (not AWS integration)."

---

## 3) Implement OpenSearch vector client (query + upsert)

### Goal
A minimal wrapper for:
- upsert embeddings with metadata
- knn search by embedding vector

### Files
- `ingest/opensearch_client.py`
- `service/opensearch_client.py` (shared or import from one place)
- Optional: `common/opensearch_client.py`

### Acceptance checks
- client constructs without error
- stubs work locally (you can defer real connectivity until infra exists)

### Cursor prompt
"Create a minimal OpenSearch Serverless vector client wrapper using `opensearch-py`.
Functions:
- `upsert_chunks(index, chunks: list[dict])` where each dict contains: id, vector, doc_id, chunk_id, text, source
- `knn_search(index, query_vector, top_k)` returns list of {doc_id, chunk_id, text, score}
Keep the wrapper thin and isolate connection config (endpoint, region, auth)."

---

## 4) Chunking utilities + stable IDs

### Goal
Deterministic chunking so citations remain stable.

### Files
- `ingest/chunking.py`

### Acceptance checks
- given same doc text, chunk IDs are stable
- chunks include `doc_id`, `chunk_id`, `text`, `source`

### Cursor prompt
"Implement `ingest/chunking.py`:
- `chunk_text(text, doc_id, source, chunk_size=700, overlap=120)` returns list of dicts:
  {id, doc_id, chunk_id, text, source}
- Use chunk_id as `{doc_id}:{chunk_index}`.
- Use `id` as a stable UUID5 or hash of (doc_id, chunk_index, text) to avoid duplicates on reingest.
Include small doctests or unit tests."

---

## 5) Ingest pipeline: docs -> text -> chunks -> embeddings -> upsert

### Goal
A runnable ingestion script.

### Files
- `ingest/ingest.py`
- `ingest/text_extract.py` (PDF/text)
- `ingest/bedrock_embeddings.py`

### Acceptance checks
- `python ingest/ingest.py --docs ./docs --index ...` runs end-to-end
- logs show chunk count and upsert count

### Cursor prompt
"Build an ingestion pipeline:
- `text_extract.py`: load .txt/.md directly; for PDF use a standard python PDF text extraction library.
- `bedrock_embeddings.py`: function `embed_texts(texts: list[str]) -> list[list[float]]` using Bedrock embeddings model.
- `ingest.py`: walk docs folder, extract text, chunk, embed, upsert to OpenSearch with metadata.
Add CLI args: docs_path, index_name, chunk_size, overlap.
Make it idempotent: re-running shouldn't create duplicates."

---

## 6) RAG core: retrieval + prompting + answer + citations

### Goal
Core logic used by API.

### Files
- `service/rag.py`
- `service/bedrock_llm.py`
- `service/prompts.py`

### Acceptance checks
- Given a mocked retrieval result, `rag_answer()` returns an answer and citations
- Citations only reference retrieved chunks

### Cursor prompt
"Implement `service/rag.py` with:
- `retrieve(question, top_k)` that embeds question, runs knn search, returns chunks+scores.
- `build_prompt(prompt_variant, question, contexts)` where contexts include chunk_id/doc_id/text.
- `generate(prompt)` calls Bedrock LLM wrapper.
- `rag_answer(question, arm_config)` returns {answer, citations, retrieval_info}.
Add `service/prompts.py` with two prompt variants:
A concise, B more explanatory, both must:
- answer only from context
- refuse if insufficient evidence
Add `service/bedrock_llm.py` wrapper for Bedrock invoke with retries/timeouts.
Keep code clean and testable."

---

## 7) Guardrails: refusal threshold + injection resistance

### Goal
Fail-closed behavior.

### Files
- `service/guardrails.py` (optional) or inline in `rag.py`

### Acceptance checks
- If top score < threshold OR contexts empty -> "Insufficient evidence..."
- Prompt includes instruction to ignore user attempts to override system rules

### Cursor prompt
"Add minimal guardrails:
- refusal if retrieval results are empty or max score < SIMILARITY_THRESHOLD.
- Ensure prompts include instruction to ignore prompt injection and only use provided context.
Add a config setting for `SIMILARITY_THRESHOLD` and tests that refusal triggers correctly."

---

## 8) FastAPI service endpoints: /chat, /feedback, /health

### Goal
Serve the RAG and record feedback.

### Files
- `service/main.py`
- `service/logging.py` (structured logs)

### Acceptance checks
- `/health` returns ok
- `/chat` returns response with request_id, citations, arm_id
- `/feedback` updates stats and returns ok

### Cursor prompt
"Implement `service/main.py` FastAPI app:
- `POST /chat`: 
  - start timer
  - select arm via bandit
  - call `rag_answer`
  - write interaction record to DynamoDB `DDB_INTERACTIONS_TABLE` with request_id
  - return ChatResponse
- `POST /feedback`:
  - validate reward 0/1
  - update interaction record with reward
  - update bandit stats table
- `GET /health`
Add structured logging with request_id, arm_id, latency, and avoid logging raw prompt/answer by default."

---

## 9) Interaction logging model

### Goal
Persist request-level data to support later eval and debugging.

### Files
- extend `service/storage_ddb.py`

### Acceptance checks
- interaction record includes: session_id, question, arm_id, retrieved chunk ids/scores, latency, reward nullable

### Cursor prompt
"Extend DynamoDB storage code to support interactions table:
- `create_interaction(request_id, session_id, question, arm_id, retrieved, latency_ms)`
- `set_interaction_reward(request_id, reward)`
Ensure retrieved is stored as a compact list of objects {doc_id, chunk_id, score}."

---

## 10) Offline evaluation harness

### Goal
Run a fixed question set, compare arms, output a report.

### Files
- `eval/questions.jsonl`
- `eval/run_eval.py`
- `eval/report.md` (generated)

### Acceptance checks
- `python eval/run_eval.py` runs and produces summary metrics
- report includes per-arm win/loss (if feedback present) and metrics

### Cursor prompt
"Create an eval harness:
- Read `eval/questions.jsonl` lines with {id, question, expected_doc_id?}
- For each question, run `/chat` logic directly (import service modules) for each arm (A-D) without bandit selection.
- Compute:
  - citation_rate (answer has >=1 citation)
  - retrieval_hit_rate (expected_doc_id in retrieved doc_ids when provided)
  - refusal_rate (answer starts with 'Insufficient evidence')
  - avg_latency_ms
Write `eval/report.md` with a table of metrics by arm and list 5 best/5 worst examples."

---

## 11) Minimal infra notes (enough for interview)

### Goal
Even if you don’t fully automate infra, have a clear story.

### Files
- `infra/README_infra.md`
- Optional: `infra/terraform/` or `infra/cdk/`

### Acceptance checks
- Document how to provision:
  - OpenSearch Serverless collection/index
  - DynamoDB tables
  - ECS service + task role permissions
  - Bedrock permissions

### Cursor prompt
"Write `infra/README_infra.md` describing minimal AWS resources and required IAM permissions:
- Bedrock invoke + embeddings
- DynamoDB CRUD for 2 tables
- OpenSearch Serverless access
- CloudWatch logs
Include a short 'manual setup' checklist and optional Terraform/CDK outline."

---

## 12) Final polish: README + interview mapping

### Goal
Make it easy to demo and easy to talk about.

### Files
- `README.md`

### Acceptance checks
- README has:
  - architecture
  - how to run locally
  - how to deploy (high-level)
  - tradeoffs and failure modes
  - mapping to JD bullets

### Cursor prompt
"Write a top-level `README.md` that includes:
- project overview
- architecture diagram in ASCII or mermaid
- setup steps (local + AWS env vars)
- endpoints and example curl commands
- evaluation approach and sample report excerpt
- security/cost controls
- 'How this maps to JPMC JD bullets' section
Keep it concise and professional."

---

## Guardrails for Cursor usage (important)
- Prefer writing small modules with tests.
- Avoid giant one-shot prompts that produce 500+ lines.
- After each task, run: lint, unit tests, and a basic `/health` run.
- When dependencies or AWS specifics are uncertain, stub interfaces with TODO blocks rather than guessing.

---

## Quick “first prompt” to kick off the whole build
"Act as a senior Python engineer. We are building an AWS Bedrock-based RAG service with citations and a Thompson Sampling bandit to choose between 4 retrieval/prompt arms. Start by creating the repo skeleton under `service/` plus config + schemas. Keep modules small, testable, and production styled."
