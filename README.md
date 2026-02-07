# AWS Bedrock RAG Service

RAG API on AWS Bedrock that answers questions over a private document set with citations. Uses a Thompson Sampling bandit to learn which retrieval/prompt configuration produces the best outcomes based on user feedback.

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────────┐
│   docs/     │────▶│  ingest pipeline │────▶│OpenSearch Serverless│
│.txt,.md,.pdf│     │chunk→embed→index │     │   (vector index)    │
└─────────────┘     └──────────────────┘     └──────────┬──────────┘
                                                        │
┌─────────────┐     ┌──────────────────┐                │
│   Client    │────▶│  FastAPI /chat   │◀───────────────┘
│             │     │  - select arm    │     ┌─────────────────────┐
│             │     │  - retrieve      │────▶│ Bedrock (Claude +   │
│             │     │  - generate      │     │ Titan embeddings)   │
│             │     │  - cite          │     └─────────────────────┘
└──────┬──────┘     └────────┬─────────┘     ┌─────────────────────┐
       │                     │               │ DynamoDB            │
       │  /feedback          │               │ - rag_bandit_stats  │
       └────────────────────▶                │ - rag_interactions  │
                             │               └─────────────────────┘
```

**Flow:** Ingest docs → chunk → embed → index. `/chat` selects arm via Thompson Sampling, retrieves top_k chunks, generates answer with citations, logs interaction. `/feedback` records reward (0/1) and updates bandit stats.

**Ingestion** is idempotent at the source-refresh level: re-running on the same documents does not create duplicates. OpenSearch Serverless vector collections do not allow specifying document IDs (`_id`) in bulk index, so we use a search+bulk delete+bulk index pattern: find existing chunks by `source`, bulk delete by internal `_id`, then bulk index the refreshed chunks. Chunks include `stable_id` (SHA256 of source + normalized text) for debugging.

## Setup

### Prerequisites

- Python 3.12+
- AWS credentials (`aws configure` or env vars)
- Terraform (for infra)

### 1. Provision infra

```bash
cd infra/terraform
terraform init && terraform apply
```

Set `.env` from outputs: `DDB_STATS_TABLE`, `DDB_INTERACTIONS_TABLE`, `OPENSEARCH_ENDPOINT`. Add `BEDROCK_MODEL_ID`, `BEDROCK_EMBED_MODEL_ID`. See [infra/README_infra.md](infra/README_infra.md).

### 2. Ingest documents

```bash
cp .env.example .env
# Edit .env with real values

# Place .txt, .md, .pdf in docs/
uv run python -m ingest.ingest --docs ./docs --index rag-chunks
```

### 3. Run locally

```bash
uv run uvicorn service.main:app --reload --port 8000
```

Or with Docker:

```bash
docker build -f service/Dockerfile -t rag-service .
docker run -p 8000:8000 --env-file .env rag-service
```

### Deploy (high-level)

For production: run the container on ECS/Fargate. Terraform provisions DynamoDB and OpenSearch Serverless; ECS task definition and service are intentionally out-of-scope for this project. In a real deployment, the ECS task role must be granted access in OpenSearch Serverless data access policies in addition to IAM. See [infra/README_infra.md](infra/README_infra.md).

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| GET | /ready | Config and backends (200=OK, 503=misconfigured) |
| POST | /chat | RAG query; returns answer, citations, arm_id |
| POST | /feedback | Submit reward (0 or 1) for a request_id |

### Example curl

```bash
# Chat
curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "s1", "question": "Who is Andrew?"}'

# Feedback (use request_id from chat response)
curl -s -X POST http://localhost:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"request_id": "YOUR_REQUEST_ID", "reward": 1}'
```

## Evaluation

Offline harness compares all four arms (A–D) on a fixed question set. Metrics: citation_rate, retrieval_hit_rate, refusal_rate, avg_latency_ms.

```bash
uv run python -m eval.run_eval
# Output: eval/reports/YYYYMMDDHHMMSS_report.md
```

**Sample report excerpt (illustrative — real metrics depend on corpus and question set):**

| arm_id | citation_rate | retrieval_hit_rate | refusal_rate | avg_latency_ms |
|--------|---------------|--------------------|--------------|----------------|
| A | 100% | 100% | 0% | 4525 |
| B | 100% | 100% | 0% | 6270 |
| C | 100% | 100% | 0% | 5650 |
| D | 100% | 100% | 0% | 7367 |

See [eval/README.md](eval/README.md) for questions format.

## Security & Cost Controls

- **Refusal threshold:** "No evidence, no answer" — if top match score is below `SIMILARITY_THRESHOLD` (default 0.4, a starting value), we refuse rather than guess. The threshold should be calibrated on an eval set; vector `_score` scale depends on the embedding model and index.
- **Input/output limits:** Question truncated to 2000 chars; answer to 10000 chars.
- **Logging:** Structured logs; raw prompt/answer not logged by default.
- **Guardrails:** Prompt injection resistance; answer-from-context only.

## Tradeoffs & Failure Modes

| Issue | Mitigation |
|-------|------------|
| Weak retrieval → hallucination | Refusal threshold; fail closed (no LLM call) |
| Vector store down | Operational error; no LLM call without retrieval. In prod: 503 with retry guidance vs 200 refusal for weak evidence. |
| Bedrock rate limits | Retries with exponential backoff |
| OpenSearch eventual consistency | Bulk index has no refresh; wait before query after ingest |

## How This Maps to JD Bullets

See [planning/jd_hints.md](planning/jd_hints.md) for the JD Area table, detailed project walkthrough, and talking points.
