# Offline Evaluation Harness

**Extracted from:** [llm_plan.md](llm_plan.md) Step 10.

**Prerequisite:** Steps 060 (RAG core), 070 (guardrails), 080 (endpoints). The eval harness imports service modules and calls `rag_answer` directly; it does not use the HTTP API.

---

## Goal

Run a fixed question set against all four arms (A–D), compare metrics, and produce a report. Supports offline analysis without bandit selection.

---

## Infrastructure / Terraform / AWS Requirements

| Category | Requirement |
|----------|-------------|
| **Terraform** | None. No new resources. |
| **AWS** | Same as running the RAG service: Bedrock (LLM + embeddings), OpenSearch Serverless. `.env` must be configured. |
| **DynamoDB** | Not required for eval. The harness does not persist interactions or update bandit stats. |
| **Env vars** | Reuses `common/config.py`: `BEDROCK_MODEL_ID`, `BEDROCK_EMBED_MODEL_ID`, `OPENSEARCH_ENDPOINT`, `AWS_REGION`, etc. Load `.env` before running. |
| **IAM** | Same as service: Bedrock `InvokeModel`, OpenSearch data access. No new permissions. |
| **Index** | OpenSearch index (e.g. `rag-chunks`) must exist and be populated. Run ingest first. |

---

## Files to Create

| File | Purpose |
|------|---------|
| `eval/questions.jsonl` | One JSON object per line: `{id, question, expected_doc_id?}` |
| `eval/run_eval.py` | Main script: read questions, run rag_answer per arm, aggregate metrics, write report |
| `eval/report.md` | Generated output (gitignored or committed per preference) |

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| Input format | JSONL for streaming and easy append |
| Arm coverage | Evaluate all 4 arms (A, B, C, D) per question; no bandit selection |
| Metrics | citation_rate, retrieval_hit_rate, refusal_rate, avg_latency_ms |
| Best/worst | 5 best and 5 worst examples (by chosen criterion, e.g. latency or retrieval hit) |
| Env loading | Require `.env`; use `python-dotenv` or pydantic-settings already in config |

---

## Input Schema: questions.jsonl

Each line is a JSON object:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | string | yes | Unique question ID for traceability |
| question | string | yes | User question |
| expected_doc_id | string | no | If present, used for retrieval_hit_rate (expected doc in retrieved) |

Example:

```jsonl
{"id": "q1", "question": "Who is Andrew?", "expected_doc_id": "Andrew_Jones_AIML_Resume"}
{"id": "q2", "question": "What skills does Andrew have?"}
```

---

## Metrics (per arm)

| Metric | Definition |
|--------|------------|
| citation_rate | Fraction of answers with ≥1 citation |
| retrieval_hit_rate | When expected_doc_id provided: fraction where expected_doc_id ∈ retrieved doc_ids |
| refusal_rate | Fraction of answers that are "Insufficient evidence in the documents." |
| avg_latency_ms | Mean latency (ms) per question for that arm |

---

## Output: eval/report.md

- Table: one row per arm (A, B, C, D) with columns: arm_id, citation_rate, retrieval_hit_rate, refusal_rate, avg_latency_ms, n_questions
- Section: 5 best examples (by retrieval hit or low latency)
- Section: 5 worst examples
- Timestamp and question count

---

## Execution Plan

### Step 1. Create eval directory and questions file

- Create `eval/` directory.
- Create `eval/questions.jsonl` with 5–10 sample questions. Include at least 2 with `expected_doc_id` for retrieval_hit_rate.
- Add `eval/__init__.py` if needed for package structure (optional; script can run as `python -m eval.run_eval` or `python eval/run_eval.py`).

### Step 2. Implement run_eval.py

- Load `.env` (via `python-dotenv` or ensure config loads it).
- Read `eval/questions.jsonl`; parse each line as JSON.
- For each question:
  - For each arm (A, B, C, D):
    - Call `rag_answer(question, arm_config)` (from `service.rag`).
    - Record: answer, citations, retrieval_info (doc_ids, scores), latency, refusal.
- Aggregate per arm: citation_rate, retrieval_hit_rate (when expected_doc_id present), refusal_rate, avg_latency_ms.
- Select 5 best and 5 worst examples (e.g. by retrieval_hit or latency).
- Write `eval/report.md` with table and example sections.
- Add CLI arg: `--questions` (default `eval/questions.jsonl`), `--report` (default `eval/report.md`), optionally `--index` for OpenSearch index.

### Step 3. Document usage

- Add `eval/README.md` (or section in top-level README) with:
  - Prerequisites: `.env` configured, index populated.
  - Command: `python -m eval.run_eval` or `uv run python eval/run_eval.py`.
  - How to add questions to `questions.jsonl`.

### Step 4. Add eval/report.md to .gitignore (optional)

- Decide whether report is generated artifact (gitignore) or committed. Recommend gitignore for reproducibility (regenerate on demand).

### Step 5. Update planning convention

- Add `100_` – Offline evaluation harness to `planning/000_rag_service_skeleton.md`.

### Step 6. Acceptance verification

- Run `python -m eval.run_eval` (or equivalent) with `.env` and populated index.
- Confirm `eval/report.md` is generated with expected structure.
- Run `pytest` (unit tests); add unit test for run_eval if desired (e.g. mock rag_answer, assert report structure).
- Run `docker build` to ensure no import/config breaks.

---

## Files to Create / Modify

| Action | File | Purpose |
|--------|------|---------|
| Create | `eval/questions.jsonl` | Sample question set |
| Create | `eval/run_eval.py` | Main eval script |
| Create | `eval/README.md` | Usage and prerequisites |
| Modify | `.gitignore` | Add `eval/report.md` (optional) |
| Modify | `planning/000_rag_service_skeleton.md` | Add 100_ to naming convention |

---

## Acceptance Criteria (Step 100)

- [x] `python -m eval.run_eval` runs and produces `eval/report.md` (requires .env + populated index).
- [x] Report includes per-arm table: citation_rate, retrieval_hit_rate, refusal_rate, avg_latency_ms.
- [x] Report includes 5 best and 5 worst examples.
- [x] Project builds: `docker build -f service/Dockerfile -t rag-service .` succeeds.
- [x] Unit tests pass: `pytest -m 'not smoke'` passes (includes tests/test_run_eval.py).
