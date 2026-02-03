# OpenSearch Vector Client

**Prerequisite:** Step 0 (repo bootstrap), Step 10 (schemas + config). OpenSearch Serverless is provisioned via Terraform; apply and verify before client use.

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| **Infrastructure** | Terraform (prefer Terraform for all infra); apply then verify as in [16_terraform_apply_verify.md](16_terraform_apply_verify.md) |
| **When not configured** | Raise explicit error on call (do not no-op) |
| **Embedding model** | Amazon Titan Text Embeddings V2, **512 dimensions** (cost reduction; avoid Titan G1/1536 or Cohere 1024 assumptions) |

---

## Infrastructure / Terraform / Env Quick Reference

| Category | Details |
|----------|---------|
| **Env** | `OPENSEARCH_ENDPOINT` (host, no https), `AWS_REGION`, optional `OPENSEARCH_VECTOR_DIMENSION` (default 512) |
| **Terraform** | `opensearch.tf`: collection (VECTORSEARCH), encryption policy, network policy, data access policy |
| **Terraform vars** | `opensearch_collection_name`, `opensearch_index_name`, `opensearch_vector_dimension` |
| **Terraform output** | `opensearch_collection_endpoint` → set as `OPENSEARCH_ENDPOINT` in `.env` |
| **Verify** | `aws opensearchserverless batch-get-collection --ids <id>` or `terraform output` |
| **Index** | Created by client on first `upsert_chunks` (dimension from config); Terraform does not create index |

---

## Goal

A minimal wrapper for:
- upsert embeddings with metadata
- knn search by embedding vector

## Files to Create

| File | Purpose |
|------|---------|
| `infra/terraform/opensearch.tf` | OpenSearch Serverless collection, policies, vector index |
| `infra/terraform/variables.tf` | Add OpenSearch vars (collection name, index name, vector dim) |
| `infra/terraform/outputs.tf` | Add collection endpoint for `OPENSEARCH_ENDPOINT` |
| `service/opensearch_client.py` | Shared client; ingest and RAG import from service |

---

## Execution Plan (Detailed)

### 1. Environment Variables

| Var | Required | Purpose |
|-----|----------|---------|
| `OPENSEARCH_ENDPOINT` | Yes (for real connectivity) | Collection endpoint, e.g. `xxx.us-east-1.aoss.amazonaws.com` (no https:// prefix) |
| `AWS_REGION` | Yes | Region for SigV4 auth; must match collection region |

Config: `settings.opensearch_endpoint`, `settings.aws_region` (already in [service/config.py](service/config.py)).

**When endpoint is empty:** `upsert_chunks` and `knn_search` **raise** `RuntimeError("OpenSearch not configured: OPENSEARCH_ENDPOINT is empty")` on call.

### 2. Infrastructure / Terraform

Add OpenSearch Serverless to [infra/terraform](infra/terraform). Apply and verify (same pattern as Step 16).

**Resources:**
- **Collection:** `aws_opensearchserverless_collection`, type `VECTORSEARCH`
- **Security policies:** data access, network, encryption (AWS-owned key)
- **Index:** Vector index with `knn_vector` dimension **512** (Titan Text Embeddings V2)
- **Data access policy:** Grant caller IAM principal `aoss:APIAccessAll` on collection
- **Network policy:** Allow access (public for dev; restrict for prod)

**Index schema:**
- `knn_vector` field: dimension **512** (Titan Text Embeddings V2; do not use 1536/Titan G1 or 1024/Cohere)
- Metadata: `doc_id` (keyword), `chunk_id` (keyword), `text` (text), `source` (keyword)

**Output:** `opensearch_collection_endpoint` for `OPENSEARCH_ENDPOINT` in `.env`

**Apply + verify step:** After `terraform apply`, verify collection endpoint is reachable (e.g. `curl` or `describe_collection`). Document in infra README.

### 3. Embedding Model: Titan Text Embeddings V2 (512 dims)

- **Model ID:** `amazon.titan-embed-text-v2:0` (or equivalent for Bedrock)
- **Dimensions:** 512 (configurable at embed-time; use 512 for cost reduction)
- **Note for ingest/RAG:** When implementing `bedrock_embeddings.py` and RAG retrieval, use Titan V2 with `dimensions=512`. Do not assume Titan G1 (1536) or Cohere (1024).

### 4. Auth (OpenSearch Serverless)

- **IAM SigV4** via `opensearch-py` `RequestsHttpConnection` and `AWSV4SignerAuth`
- Credentials from boto3 default chain
- IAM principal needs `aoss:APIAccessAll` via data access policy

### 5. Client Implementation

```python
# service/opensearch_client.py
OPENSEARCH_NOT_CONFIGURED_MSG = "OpenSearch not configured: OPENSEARCH_ENDPOINT is empty"

def _get_client():
    """Build OpenSearch client with SigV4 auth."""
    if not settings.opensearch_endpoint:
        raise RuntimeError(OPENSEARCH_NOT_CONFIGURED_MSG)
    creds = boto3.Session().get_credentials()
    auth = AWSV4SignerAuth(creds, settings.aws_region)
    return OpenSearch(...)
```

- **Not configured:** Both `upsert_chunks` and `knn_search` check endpoint and **raise** `RuntimeError(OPENSEARCH_NOT_CONFIGURED_MSG)` before any network call.
- **Index creation:** Terraform creates index; client assumes it exists.

### 6. API Signatures

```python
def upsert_chunks(index: str, chunks: list[dict]) -> None:
    """Upsert chunks. Each dict: id, vector, doc_id, chunk_id, text, source.
    Raises RuntimeError if OPENSEARCH_ENDPOINT is empty."""

def knn_search(index: str, query_vector: list[float], top_k: int) -> list[dict]:
    """KNN search. Returns list of {doc_id, chunk_id, text, score}.
    Raises RuntimeError if OPENSEARCH_ENDPOINT is empty."""
```

### 7. Tests

- **Not configured:** When endpoint is empty, both functions raise `RuntimeError` with clear message. No boto3/network calls.
- **With mock:** Patch `_get_client` to return Mock; assert `bulk` and `search` called with expected args. Use stub env `OPENSEARCH_ENDPOINT=stub` in conftest for tests that need a client.

### 8. Dependencies

- `opensearch-py`, `boto3` (already present)
- Verify `requests-aws4auth` if needed for SigV4

---

## Acceptance Criteria

- Terraform creates OpenSearch Serverless collection and index (dimension 512)
- `terraform apply` and verify step succeed
- When endpoint empty: `upsert_chunks` and `knn_search` raise `RuntimeError`
- When endpoint set: client connects; `upsert_chunks` and `knn_search` work
- Unit tests cover raise-on-empty and mocked client calls

---

## Infrastructure Checklist

1. OpenSearch Serverless collection (VECTORSEARCH) created via Terraform
2. Vector index created with dimension **512**
3. Data access policy grants IAM principal access
4. Network policy allows access from app
5. `terraform apply` and verify complete
6. `OPENSEARCH_ENDPOINT` set in `.env` from Terraform output
