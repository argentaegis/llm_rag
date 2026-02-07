# Ingest Pipeline

Ingest documents from a local folder into OpenSearch Serverless. Extracts text, chunks it, embeds via Bedrock Titan V2, and upserts to a vector index for RAG retrieval.

## Prerequisites

- **`.env` file** – Required for all entrypoints. Copy from root: `cp .env.example .env`, then set real values as needed.
- **Python 3.12+** with project installed: `pip install -e .`
- **AWS credentials** configured (`aws configure` or env vars)
- **OpenSearch Serverless** provisioned via Terraform ([planning/030_opensearch_client.md](../planning/030_opensearch_client.md))
- **IAM permissions**: Bedrock `InvokeModel` (embeddings), OpenSearch Serverless data access

## Environment Variables

Set these before running (e.g. in `.env` or export):

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENSEARCH_ENDPOINT` | Yes | Collection endpoint (no `https://`). From Terraform: `terraform output opensearch_collection_endpoint` |
| `AWS_REGION` | Yes | Region (e.g. `us-east-1`), must match collection |
| `BEDROCK_EMBED_MODEL_ID` | Yes | Titan V2, e.g. `amazon.titan-embed-text-v2:0` |
| `BEDROCK_MODEL_ID` | Yes | For config; use stub for ingest-only if needed |
| `DDB_STATS_TABLE` | Yes | DynamoDB table (from config); use `rag_bandit_stats` |
| `DDB_INTERACTIONS_TABLE` | Yes | DynamoDB table; use `rag_interactions` |

## Usage

Place `.txt`, `.md`, and `.pdf` files in `docs/` at the repo root (create the folder if needed). After successful ingest, files are moved to `ingested/` by default.

### Basic

```bash
python -m ingest.ingest --docs ./docs --index rag-chunks
```

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--docs` | `./docs` | Path to folder containing documents |
| `--index` | `rag-chunks` | OpenSearch index name |
| `--chunk-size` | 800 | Max characters per chunk |
| `--overlap` | 150 | Overlap between adjacent chunks |
| `--ingested` | `./ingested` | Move processed files here after ingest |
| `--no-move` | | Do not move files (keep in `--docs`) |

### Examples

```bash
# Ingest from ./docs into default index
python -m ingest.ingest

# Ingest from a custom folder
python -m ingest.ingest --docs /path/to/my/docs

# Use custom chunk params
python -m ingest.ingest --docs ./docs --chunk-size 1000 --overlap 200

# Target a different index
python -m ingest.ingest --docs ./docs --index my-index
```

## Supported File Types

- `.txt` – Plain text (UTF-8)
- `.md` – Markdown
- `.pdf` – PDF (via pypdf)

Files are discovered recursively under `--docs`. Unsupported extensions are skipped. Extraction errors log a warning and skip that file.

## Pipeline Flow

1. **Walk** – Recursively find `.txt`, `.md`, `.pdf` under `--docs`
2. **Extract** – Read text from each file
3. **Chunk** – Split into overlapping chunks (stable IDs via SHA256)
4. **Embed** – Bedrock Titan V2, 512 dimensions
5. **Upsert** – Bulk index chunks into OpenSearch
6. **Move** – Move processed files to `--ingested` (default `./ingested`), preserving subdir structure

Chunks include: `stable_id`, `doc_id`, `chunk_id`, `text`, `source`, `vector`.

## Idempotency

Re-running ingest on the same documents does not create duplicates. We search for existing documents by `source`, bulk delete them by `_id`, then bulk index the new chunks. Chunks include `stable_id` (32-char hex from sha256(source||normalized_text)) for debugging.

## Output

- Logs chunk count and index name on success
- Skips files that fail extraction (logs warning)
- Exits with code 1 if `--docs` is not a directory

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: No module named 'pypdf'` | Run `pip install -e .` |
| `OpenSearch not configured: OPENSEARCH_ENDPOINT is empty` | Set `OPENSEARCH_ENDPOINT` from Terraform output |
| `ValidationError` for Settings | Set all required env vars (see table above) |
| `AccessDenied` / 403 | Check IAM has Bedrock + OpenSearch Serverless permissions |
