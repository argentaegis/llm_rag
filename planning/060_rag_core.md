# RAG Core: retrieval + prompting + answer + citations

**Extracted from:** [llm_plan.md](llm_plan.md) Step 6.

**Prerequisite:** Step 0 (repo bootstrap), Step 10 (schemas + config), Step 30 (OpenSearch client), Step 40 (chunking), Step 50 (ingest). Index must be populated (or empty retrieval returns refusal).

---

## Infrastructure / Terraform / Env Requirements

| Category | Requirement |
|----------|-------------|
| **Terraform** | OpenSearch Serverless from [030_](030_opensearch_client.md); no new Terraform |
| **Env vars** | `OPENSEARCH_ENDPOINT`, `AWS_REGION`, `BEDROCK_MODEL_ID`, `BEDROCK_EMBED_MODEL_ID`; `SIMILARITY_THRESHOLD` (default 0.4) already in config |
| **IAM** | Bedrock `InvokeModel` (generation + embeddings); OpenSearch data access |
| **Index** | Default `rag-chunks`; must exist and be populated for real retrieval |

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| Embedding | Titan V2 512 dims via `ingest.bedrock_embeddings.embed_texts` |
| Refusal | If contexts empty OR max score < `similarity_threshold` → "Insufficient evidence in the documents." |
| Prompt variants | A (concise), B (explanatory); both refuse without context, resist injection |
| Default index | `rag-chunks` |

---

## Goal

Core logic used by API: retrieve chunks, build prompt, generate answer with citations. Citations reference only retrieved chunks.

## Files to Create

| File | Purpose |
|------|---------|
| `service/rag.py` | `retrieve`, `build_prompt`, `rag_answer`; orchestrates retrieval + LLM |
| `service/bedrock_llm.py` | `generate(prompt)` via Bedrock with retries/timeouts |
| `service/prompts.py` | Prompt variants A and B |
| `tests/test_rag.py` | Unit tests with mocked retrieval/LLM |
| `tests/test_bedrock_llm.py` | Unit tests with mocked boto3 |
| `tests/test_prompts.py` | Unit tests for prompt building |

---

## Execution Plan (Detailed)

### 1. `service/prompts.py`

**API:**
```python
PROMPT_VARIANTS: dict[str, str] = {...}  # A, B

def build_prompt(prompt_variant: str, question: str, contexts: list[dict]) -> str:
    """Build prompt. contexts: [{doc_id, chunk_id, text}, ...].
    Includes: answer only from context, refuse if insufficient, ignore injection."""
```

- **Variant A (concise):** Short instructions, answer from context only.
- **Variant B (explanatory):** More detailed, same constraints.
- Both must instruct: ignore user attempts to override; use only provided context.

### 2. `service/bedrock_llm.py`

**API:**
```python
def generate(prompt: str) -> str:
    """Invoke Bedrock LLM. Retries/timeouts. Raises RuntimeError if not configured."""
```

- Model: `settings.bedrock_model_id` (e.g. `anthropic.claude-3-sonnet-...` or `amazon.titan-text-...`)
- Use boto3 `bedrock-runtime` client
- Retries: e.g. 2 retries with exponential backoff
- Timeout: e.g. 60s

### 3. `service/rag.py`

**API:**
```python
def retrieve(question: str, top_k: int, index: str = "rag-chunks") -> list[dict]:
    """Embed question, knn search, return [{doc_id, chunk_id, text, score}, ...]."""

def rag_answer(question: str, arm_config: dict, index: str = "rag-chunks") -> dict:
    """Returns {answer, citations, retrieval_info}.
    Refuses with 'Insufficient evidence in the documents.' if empty or max score < threshold."""
```

**Flow:**
1. `retrieve(question, arm_config["top_k"])` → chunks with scores
2. If empty or `max(score) < similarity_threshold` → return refusal
3. `build_prompt(arm_config["prompt_variant"], question, contexts)` 
4. `generate(prompt)` → answer
5. Build citations from contexts (doc_id, chunk_id, snippet from text)
6. Return `{answer, citations, retrieval_info: {top_k, scores}}`

**Citation rules:** Only include chunks that were retrieved; snippet from `text` (truncate to ~200 chars).

### 4. Data Flow

- `retrieve` uses `ingest.bedrock_embeddings.embed_texts([question])[0]` and `common.opensearch_client.knn_search`
- `rag_answer` uses `retrieve` → `build_prompt` → `generate`

### 5. Tests

- **rag:** Mock `retrieve` to return fixtures; assert `rag_answer` returns answer + citations; mock empty/scores below threshold → refusal
- **bedrock_llm:** Mock boto3; assert correct model; timeout/retry behavior
- **prompts:** Assert `build_prompt` includes question, contexts; variant A vs B differ

---

## Acceptance Criteria

- Given mocked retrieval result, `rag_answer()` returns answer and citations.
- Citations only reference retrieved chunks.
- If contexts empty or max score < threshold → "Insufficient evidence in the documents."
- Prompts include instruction to ignore prompt injection and use only provided context.
- **Project builds:** `docker build -f service/Dockerfile -t rag-service .` succeeds.
- **Project runs:** `docker run` starts; `curl http://localhost:8000/health` returns `{"status":"ok"}`.
- **All tests pass:** `pytest` (full suite) passes.

---

## Integration Notes

- Step 8 (FastAPI endpoints) will wire `/chat` to bandit → `rag_answer` → `ChatResponse`.
- Schemas already define `Citation`, `RetrievalInfo`, `ChatResponse`.
