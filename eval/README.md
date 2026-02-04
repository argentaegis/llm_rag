# Offline Evaluation Harness

Run a fixed question set against all four RAG arms (A–D), compare metrics, and produce a report. Uses default temperature 0.2.

## Prerequisites

- `.env` configured with AWS/Bedrock/OpenSearch (same as the RAG service)
- OpenSearch index (e.g. `rag-chunks`) populated via the ingest pipeline

## Usage

From the repo root:

```bash
# Using uv
uv run python -m eval.run_eval

# Or with venv activated
python -m eval.run_eval
```

## Options

| Option | Default | Description |
|--------|---------|-------------|
| `--questions` | `eval/questions.jsonl` | Path to questions JSONL file |
| `--report` | `eval/reports/YYYYMMDDHHMMSS_report.md` (timestamped) | Output report path |
| `--index` | `rag-chunks` | OpenSearch index name |

Example:

```bash
uv run python -m eval.run_eval --questions eval/questions.jsonl --report eval/reports/20250101120000_report.md --index rag-chunks
```

## Questions Format

Each line in the questions file is a JSON object:

```jsonl
{"id": "q1", "question": "Who is Andrew?", "expected_doc_id": "Andrew_Jones_AIML_Resume"}
{"id": "q2", "question": "What skills does Andrew have?"}
```

- `id` (required): Unique identifier
- `question` (required): User question
- `expected_doc_id` (optional): If provided, used to compute retrieval_hit_rate

## Metrics

- **citation_rate**: Fraction of answers with ≥1 citation
- **retrieval_hit_rate**: When expected_doc_id provided, fraction where expected doc was in retrieved set
- **refusal_rate**: Fraction of answers that are "Insufficient evidence in the documents."
- **avg_latency_ms**: Mean latency per question per arm

## Output

The report (default `eval/reports/YYYYMMDDHHMMSS_report.md`) includes:

- Per-arm metrics table
- 5 best examples (by retrieval hit and latency)
- 5 worst examples
