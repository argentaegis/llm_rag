# Interaction Logging Model

**Extracted from:** [llm_plan.md](llm_plan.md) Step 9.

**Prerequisite:** Step 80 (FastAPI endpoints). The interactions table and core storage functions were implemented in Step 80.

---

## Goal

Persist request-level data to support later eval and debugging. Ensure the interaction record schema is complete and documented.

---

## Infrastructure / Terraform / AWS Requirements

| Category | Requirement |
|----------|-------------|
| **Terraform** | None. `rag_interactions` table already exists (created in Step 80). |
| **DynamoDB** | No schema changes. Table has `request_id` (PK); attributes are schemaless. |
| **Env vars** | `DDB_INTERACTIONS_TABLE` — already in config. |
| **IAM** | No new permissions. |

---

## Current State (from Step 80)

Already implemented in `service/storage_ddb.py`:

- `create_interaction(request_id, session_id, question, arm_id, retrieved, latency_ms)`
- `get_interaction(request_id)`
- `set_interaction_reward(request_id, reward)`
- `retrieved` stored as list of `{doc_id, chunk_id, score}` (scores as Decimal)
- DynamoDB item: `request_id`, `session_id`, `question`, `arm_id`, `retrieved`, `latency_ms`, `created_at`; `reward` added on feedback

---

## Acceptance Criteria (from llm_plan)

- [x] session_id
- [x] question
- [x] arm_id
- [x] retrieved chunk ids/scores
- [x] latency
- [x] reward nullable (added via `set_interaction_reward`)

---

## Execution Plan (Option A: Verification Only)

### Step 1. Verify schema

Confirm in `service/storage_ddb.py`:
- `create_interaction` writes: request_id, session_id, question, arm_id, retrieved, latency_ms, created_at
- `get_interaction` returns the full item
- `set_interaction_reward` adds/updates `reward` (0 or 1)
- `retrieved` is list of `{doc_id, chunk_id, score}` with scores as Decimal

### Step 2. Document interaction record schema

Add "Interaction logging model" section to `service/README_service.md` (or module docstring) with the schema table below.

### Step 3. Add unit tests for interaction storage

Add tests in `tests/test_storage_ddb.py` (or `tests/test_storage_interactions.py`):

- **test_create_interaction_writes_required_fields** — Mock `_get_interactions_table`; call `create_interaction`; assert `put_item` called with Item containing request_id, session_id, question, arm_id, retrieved, latency_ms, created_at.
- **test_create_interaction_converts_float_scores_to_decimal** — Call with retrieved containing float scores; assert put_item Item has Decimal in retrieved[].score.
- **test_get_interaction_returns_item** — Mock get_item returning Item; assert get_interaction returns it.
- **test_get_interaction_returns_none_when_missing** — Mock get_item with no Item; assert get_interaction returns None.
- **test_set_interaction_reward_updates_reward** — Mock update_item; call set_interaction_reward; assert update_item called with reward 0 or 1.

### Step 4. Update planning convention

Add `90_` to naming list in `planning/000_rag_service_skeleton.md` (already done).

### Step 5. Acceptance verification

- Run `pytest` (unit tests)
- Run `docker build`
- Run smoke tests if service is up

---

## Files to Create / Modify

| Action | File | Purpose |
|--------|------|---------|
| Modify | `tests/test_storage_ddb.py` | Add unit tests for create_interaction, get_interaction, set_interaction_reward |
| Modify | `service/README_service.md` | Add "Interaction logging model" section with schema |
| Modify | `planning/000_rag_service_skeleton.md` | Add `90_` to naming convention (done) |

---

## Interaction Record Schema

| Attribute | Type | When set | Notes |
|-----------|------|----------|-------|
| request_id | S (PK) | create | UUID4 |
| session_id | S | create | From ChatRequest |
| question | S | create | From ChatRequest |
| arm_id | S | create | A/B/C/D |
| retrieved | L | create | [{doc_id, chunk_id, score}, ...]; scores as Decimal |
| latency_ms | N | create | Integer |
| created_at | S | create | ISO timestamp |
| reward | N | feedback | 0 or 1; absent until feedback |

---

## Acceptance Criteria (Step 90)

- [x] Unit tests for create_interaction, get_interaction, set_interaction_reward pass.
- [x] Interaction record schema documented in README.
- [x] Schema verification confirms all required fields present.
- [x] **Project builds:** `docker build -f service/Dockerfile -t rag-service .` succeeds.
- [x] **All tests pass:** `pytest` (unit tests) passes. Smoke tests require full RAG service running.
