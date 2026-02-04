# Chunking Utilities + Stable IDs

**Prerequisite:** Step 0 (repo bootstrap), Step 10 (schemas + config). No Terraform or AWS resources required; chunking is pure Python. Required for Step 5 (ingest pipeline) and aligns with [opensearch_client](030_opensearch_client.md) chunk schema.

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| Chunk size / overlap | 800 chars, 150 overlap |
| Stable ID | SHA256 hex of `f"{doc_id}:{chunk_index}:{text}"` |
| overlap >= chunk_size | Clamp to `min(overlap, chunk_size - 1)` |
| Package layout | `ingest/` folder; add to pyproject packages |

---

## Goal

Deterministic chunking for stable citations. Produce chunks with `id`, `doc_id`, `chunk_id`, `text`, `source` ready for embedding and upsert to OpenSearch.

## Files to Create

| File | Purpose |
|------|---------|
| `ingest/chunking.py` | `chunk_text()` returns list of chunk dicts with stable IDs |
| `ingest/__init__.py` | Package init (optional, for clean imports) |
| `tests/test_chunking.py` | Unit tests for stability, overlap, edge cases |
| `pyproject.toml` | Add `ingest*` to packages |

---

## Execution Plan (Detailed)

### 1. API Signature

```python
def chunk_text(
    text: str,
    doc_id: str,
    source: str,
    chunk_size: int = 800,
    overlap: int = 150,
) -> list[dict]:
```

### 2. Logic

- Empty `text` → return `[]`
- Clamp: `overlap = min(overlap, chunk_size - 1)` if `chunk_size > 0`
- Sliding window: chunk i = `text[start : start + chunk_size]` where `start = i * (chunk_size - overlap)`
- For each chunk: compute `id = hashlib.sha256(f"{doc_id}:{i}:{chunk_text}".encode()).hexdigest()`
- Return list of `{id, doc_id, chunk_id, text, source}` where `chunk_id = f"{doc_id}:{i}"`

### 3. Chunk Schema (aligns with [030_opensearch_client](030_opensearch_client.md))

| Field | Example |
|-------|---------|
| id | sha256 hex |
| doc_id | from arg |
| chunk_id | `{doc_id}:0`, `{doc_id}:1`, ... |
| text | chunk substring |
| source | from arg |

### 4. Tests

| Test | Assertion |
|------|-----------|
| `test_empty_text_returns_empty_list` | `chunk_text("", "d1", "s") == []` |
| `test_short_text_single_chunk` | text < 800 chars → 1 chunk, chunk_id `d1:0` |
| `test_stability` | Same input → same `id` and `chunk_id` on repeated calls |
| `test_overlap_boundary` | 2+ chunks; last N chars of chunk i == first N chars of chunk i+1 (N=overlap) |
| `test_chunk_id_format` | All chunk_ids match `{doc_id}:{i}` |
| `test_schema_fields` | Each chunk has `id`, `doc_id`, `chunk_id`, `text`, `source` |
| `test_overlap_clamped` | overlap=900, chunk_size=800 → no crash, sensible chunks |

### 5. Dependencies

- **stdlib only:** `hashlib` (no new pyproject.toml deps)

### 6. Verification

- `pytest tests/test_chunking.py -v` passes
- `pytest` (full suite) passes

---

## Acceptance Criteria

- Given same doc text, chunk IDs are stable across calls.
- Chunks include `id`, `doc_id`, `chunk_id`, `text`, `source`.
- `chunk_id` format: `{doc_id}:{chunk_index}`.
- Unit tests cover stability, overlap, empty/short text, and `chunk_id` format.
- Output schema matches OpenSearch client expectation (minus `vector`, added by embeddings step).

---

## Integration Notes

- **Ingest pipeline (Step 5):** Will call `chunk_text()`, then `embed_texts()` on chunk texts, then `upsert_chunks()` with `id`, `doc_id`, `chunk_id`, `text`, `source`, and `vector`.
- **RAG retrieval:** Citations reference `doc_id` and `chunk_id` from retrieved chunks.
