# Tools

## export_aws_to_env.sh

Append AWS credentials from `aws configure` (or env) to `.env`. Use when the Docker container needs credentials.

```bash
./tools/export_aws_to_env.sh
```

## verify_docker_config.sh

Verify Docker container configuration. Use when `/chat` returns 500 or smoke tests fail.

**Usage (from repo root):**

```bash
# Check a running service at localhost:8000
./tools/verify_docker_config.sh

# Start container with --env-file .env, verify, then stop
./tools/verify_docker_config.sh --start
```

Requires: `.env`, `curl`, `docker`. The script calls `/ready` and reports which backends are configured.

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
