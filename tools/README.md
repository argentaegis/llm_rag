# Tools

## reset_and_reingest.py

Reset the RAG index and re-ingest from scratch. Use when you have duplicate embeddings or want a clean slate.

**Steps:**
1. Copy files from `ingested/` back to `docs/`
2. Delete the OpenSearch `rag-chunks` index
3. Wait 30s for delete to propagate (OpenSearch Serverless)
4. Run the ingest pipeline

**Usage (from repo root):**

```bash
python tools/reset_and_reingest.py
```

**Prerequisites:** `.env` configured, AWS credentials, OpenSearch Serverless and Bedrock available.
