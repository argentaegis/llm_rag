# RAG Service

FastAPI service for AWS Bedrock RAG with citations and Thompson Sampling bandit.

## Quick Run (Docker)

From the repo root:

```bash
docker build -f service/Dockerfile -t rag-service .
docker run -p 8000:8000 rag-service
```

Then:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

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

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| POST | /chat | Chat with RAG (coming in Step 8) |
| POST | /feedback | Submit feedback (coming in Step 8) |
