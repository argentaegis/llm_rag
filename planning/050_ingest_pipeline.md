# Ingest Pipeline: docs -> text -> chunks -> embeddings -> upsert

**Extracted from:** [llm_plan.md](llm_plan.md) Step 5.

**Prerequisite:** Step 0 (repo bootstrap), Step 10 (schemas + config), Step 30 (OpenSearch client), Step 40 (chunking). OpenSearch Serverless must be provisioned via Terraform; apply and verify per [016_terraform_apply_verify](016_terraform_apply_verify.md).

---

## Infrastructure / Terraform / Env Requirements

| Category | Requirement |
|----------|-------------|
| **Terraform** | OpenSearch Serverless from [030_opensearch_client](030_opensearch_client.md); no new Terraform for ingest |
| **Env vars** | `OPENSEARCH_ENDPOINT`, `AWS_REGION`, `BEDROCK_EMBED_MODEL_ID` (Titan V2, e.g. `amazon.titan-embed-text-v2:0`); AWS credentials (boto3 default chain) |
| **IAM** | Bedrock `InvokeModel` for embeddings; OpenSearch data access policy (caller principal) per 030_ |
| **Local** | `docs/` folder for input; optional `./docs` default |

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| Embedding model | Titan Text Embeddings V2, 512 dimensions (per [030_](030_opensearch_client.md)) |
| Chunk params | 800/150 (per [040_](040_chunking_utilities.md)); overridable via CLI |
| Idempotency | Stable chunk `id` (SHA256) = upsert overwrite; re-run does not create duplicates |
| Default index | `rag-chunks` (matches Terraform `opensearch_index_name`) |

---

## Goal

A runnable ingestion script: walk docs folder, extract text, chunk, embed, upsert to OpenSearch with metadata. Idempotent so re-running does not create duplicates.

## Files to Create

| File | Purpose |
|------|---------|
| `ingest/text_extract.py` | Load .txt/.md directly; PDF via standard library (e.g. PyMuPDF or pypdf) |
| `ingest/bedrock_embeddings.py` | `embed_texts(texts: list[str]) -> list[list[float]]` using Bedrock Titan V2 |
| `ingest/ingest.py` | CLI: walk docs, extract, chunk, embed, upsert |
| `tests/test_text_extract.py` | Unit tests for text extraction |
| `tests/test_bedrock_embeddings.py` | Unit tests with mocked boto3 |
| `tests/test_ingest.py` | Integration-style tests (mocked Bedrock + OpenSearch) |

---

## Execution Plan (Detailed)

### 1. `ingest/text_extract.py`

**API:**
```python
def extract_text(path: Path) -> str:
    """Extract text from .txt, .md, or .pdf. Raises ValueError for unsupported format."""
```

- `.txt`, `.md`: read as UTF-8
- `.pdf`: use PyMuPDF (`fitz`) or `pypdf`; prefer `pypdf` for fewer deps if sufficient
- Unsupported extension → `ValueError`

### 2. `ingest/bedrock_embeddings.py`

**API:**
```python
def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed texts via Bedrock Titan V2. Returns 512-dim vectors. Raises RuntimeError if not configured."""
```

- Model: `settings.bedrock_embed_model_id` (e.g. `amazon.titan-embed-text-v2:0`)
- Dimensions: 512 (Titan V2)
- Batch: Bedrock supports batch; call in batches (e.g. 25) to respect limits
- When model not configured: raise `RuntimeError` (similar to OpenSearch client)
- Use boto3 `bedrock-runtime` client

### 3. `ingest/ingest.py`

**CLI:**
```
python -m ingest.ingest --docs ./docs [--index rag-chunks] [--chunk-size 800] [--overlap 150]
```

**Flow:**
1. Walk `--docs` for `.txt`, `.md`, `.pdf`
2. For each file: `extract_text` → `chunk_text` (from [040_](040_chunking_utilities.md))
3. Collect all chunks; batch embed via `embed_texts`
4. Add `vector` to each chunk; call `opensearch_client.upsert_chunks(index, chunks)`
5. Log chunk count and upsert count

**Idempotency:** Chunk `id` is stable (SHA256). `upsert_chunks` uses `id` as `_id`; re-ingest overwrites, no duplicates.

### 4. Dependencies

- **pypdf** or **PyMuPDF** for PDF extraction (add to `pyproject.toml`)
- **boto3** (already present)
- Import `common.opensearch_client` and `ingest.chunking`

### 5. Config

- `BEDROCK_EMBED_MODEL_ID` already in config
- Add `opensearch_default_index: str = "rag-chunks"` to config if needed, or use CLI/constant

### 6. Tests

- **text_extract:** .txt/.md content; .pdf fixture; unsupported extension raises
- **bedrock_embeddings:** mock boto3; assert correct model/dimensions; empty input → []
- **ingest:** mock extract, embed, upsert; assert CLI runs and calls pipeline correctly

---

## Acceptance Criteria

- `python -m ingest.ingest --docs ./docs --index rag-chunks` runs end-to-end when OpenSearch and Bedrock configured.
- Logs show chunk count and upsert count.
- Re-running does not create duplicate chunks (idempotent via stable IDs).
- **Project builds:** `docker build -f service/Dockerfile -t rag-service .` succeeds.
- **Project runs:** `docker run` starts; `curl http://localhost:8000/health` returns `{"status":"ok"}`.
- **All tests pass:** `pytest` (full suite) passes.

---

## Integration Notes

- Pipeline consumes output of [040_chunking_utilities](040_chunking_utilities.md) and writes to [030_opensearch_client](030_opensearch_client.md).
- RAG retrieval (Step 6) will use the same index for `knn_search`.
