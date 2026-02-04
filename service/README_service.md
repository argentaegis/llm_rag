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

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| POST | /chat | Chat with RAG (coming in Step 8) |
| POST | /feedback | Submit feedback (coming in Step 8) |
