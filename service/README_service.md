# RAG Service

FastAPI service for AWS Bedrock RAG with citations and Thompson Sampling bandit.

## Quick Run (Docker)

From the repo root (requires `.env` with AWS/Bedrock/OpenSearch/DynamoDB config):

```bash
docker build -f service/Dockerfile -t rag-service .
docker run -p 8000:8000 --env-file .env rag-service
```

If `/chat` returns 500, the container may lack AWS credentials. Pass them via `.env` (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY) or mount credentials:

```bash
docker run -p 8000:8000 -v ~/.aws:/root/.aws:ro --env-file .env rag-service
```

Then:

```bash
curl http://localhost:8000/health
# {"status":"ok"}

# Verify chat backends are configured
curl http://localhost:8000/ready
# 200 + {"ready":true,"checks":{...}} if OK; 503 if misconfigured
```

## Verify Docker configuration

If `/chat` returns 500 or smoke tests fail, the container may be misconfigured:

```bash
# Check running service
./tools/verify_docker_config.sh

# Or start container with correct env and verify
./tools/verify_docker_config.sh --start
```

Ensure `docker run` includes `--env-file .env` so the container gets AWS/Bedrock/OpenSearch/DynamoDB config. The `/ready` endpoint reports which backends are configured (200=OK, 503=misconfigured).

## Local Run

```bash
cp .env.example .env
# Edit .env with your values

pip install -e .
uvicorn service.main:app --reload --port 8000
```

## Test RAG Pipeline (manual)

Run the RAG pipeline directly from Python to verify retrieval and generation. Requires `.env` configured and index populated.

```bash
uv run python -c "
from service.rag import rag_answer
result = rag_answer('Who is Andrew?', {'top_k': 4, 'prompt_variant': 'A'})
print('Answer:', result['answer'])
print('Citations:', len(result['citations']))
print('Scores:', result['retrieval_info']['scores'])
"
```

Or with venv activated:

```bash
python -c "
from service.rag import rag_answer
result = rag_answer('Who is Andrew?', {'top_k': 4, 'prompt_variant': 'A'})
print('Answer:', result['answer'])
print('Citations:', len(result['citations']))
print('Scores:', result['retrieval_info']['scores'])
"
```

## Offline evaluation

Run the eval harness to compare all four arms (A–D) on a fixed question set and produce a report. Requires `.env` configured and OpenSearch index populated.

```bash
# Default: eval/questions.jsonl → eval/reports/YYYYMMDDHHMMSS_report.md, index rag-chunks
uv run python -m eval.run_eval
```

With options:

```bash
uv run python -m eval.run_eval --questions eval/questions.jsonl --report eval/reports/20250101120000_report.md --index rag-chunks
```

Or with venv activated:

```bash
python -m eval.run_eval
```

The report (default `eval/reports/YYYYMMDDHHMMSS_report.md`) includes per-arm metrics (citation_rate, retrieval_hit_rate, refusal_rate, avg_latency_ms) and 5 best / 5 worst examples. See [eval/README.md](../eval/README.md) for questions format and metrics.

## Guardrails

The RAG service enforces fail-closed behavior through configurable guardrails.

### Refusal threshold

If no chunks are retrieved, or the maximum retrieval score is below `SIMILARITY_THRESHOLD` (default 0.4), the service returns "Insufficient evidence in the documents." without calling the LLM. A score exactly at the threshold is accepted. Set `SIMILARITY_THRESHOLD` in `.env` to tune sensitivity.

### Injection resistance

Prompt variants instruct the LLM to answer only from provided context and to resist user attempts to override system rules. Both variants A and B include explicit instructions to ignore prompt injection and refuse when context is insufficient.

### Input length limits

Questions are truncated to `MAX_QUESTION_CHARS` (default 2000) before retrieval. Overlong input is trimmed to avoid embedding and search overhead.

### Output truncation

Answers are truncated to `MAX_ANSWER_CHARS` (default 10000) after generation. This caps response size and helps prevent runaway output.

### Extending guardrails

The `service/guardrails.py` module uses discrete functions (`should_refuse`, `truncate_question`, `truncate_answer`) that can be composed. To add new guardrails, add functions to the module and invoke them from the appropriate place in the RAG pipeline (e.g. `service/rag.py`).

## Smoke tests

Requires the service to be running. Run with:

```bash
pytest tests/smoke/ -m smoke -v
```

Or with a custom URL:

```bash
SERVICE_URL=http://localhost:8000 pytest tests/smoke/ -m smoke -v
```

Smoke tests are excluded from the default `pytest` run (unit tests only).

## Interaction logging model

Each chat request is logged to the `rag_interactions` DynamoDB table for eval and debugging. Records are created on `/chat` and updated on `/feedback` when a reward is submitted.

| Attribute   | Type | When set | Notes                                                                 |
|-------------|------|----------|-----------------------------------------------------------------------|
| request_id  | S (PK) | create | UUID4                                                                 |
| session_id  | S    | create   | From ChatRequest                                                      |
| question    | S    | create   | From ChatRequest                                                      |
| arm_id      | S    | create   | A/B/C/D                                                               |
| retrieved   | L    | create   | [{doc_id, chunk_id, score}, ...]; scores as Decimal                   |
| latency_ms  | N    | create   | Integer                                                               |
| created_at  | S    | create   | ISO timestamp                                                         |
| reward      | N    | feedback | 0 or 1; absent until feedback                                        |

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| GET | /ready | Readiness: config and backends for /chat (200=OK, 503=misconfigured) |
| POST | /chat | Chat with RAG; returns answer, citations, arm_id, request_id |
| POST | /feedback | Submit feedback (reward 0 or 1) for a chat request |

### Exercise endpoints with curl

With the server running (`docker run -p 8000:8000 --env-file .env rag-service` or `uvicorn service.main:app --port 8000`):

```bash
# 0. Verify backends are ready (200 = OK)
curl -s http://localhost:8000/ready

# 1. Health check
curl -s http://localhost:8000/health

# 2. Chat (requires AWS/Bedrock/OpenSearch configured; index populated)
curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "s1", "question": "Who is Andrew?"}'

# 3. Chat with optional max_tokens and temperature
curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "s1", "question": "What skills does Andrew have?", "max_tokens": 256, "temperature": 0.2}'

# 4. Feedback (requires a real request_id from step 2)
# Replace YOUR_REQUEST_ID with the request_id from a prior chat response
curl -s -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"request_id": "YOUR_REQUEST_ID", "reward": 1}'

# 5. Feedback with unknown request_id (expect 404)
curl -s -w "\nHTTP_STATUS:%{http_code}\n" -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"request_id": "00000000-0000-0000-0000-000000000000", "reward": 1}'
```

**Full flow (chat → feedback):**

```bash
RESP=$(curl -s -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d '{"session_id":"demo","question":"Who is Andrew?"}')
REQUEST_ID=$(echo "$RESP" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('request_id',''))" 2>/dev/null) || true
if [ -n "$REQUEST_ID" ]; then
  echo "request_id: $REQUEST_ID"
  curl -s -X POST http://localhost:8000/feedback -H "Content-Type: application/json" -d "{\"request_id\":\"$REQUEST_ID\",\"reward\":1}"
else
  echo "Chat failed. Check: curl -s http://localhost:8000/ready"
fi
```
