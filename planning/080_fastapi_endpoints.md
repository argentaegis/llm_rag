# FastAPI Service Endpoints: /chat, /feedback, /health

**Extracted from:** [llm_plan.md](llm_plan.md) Step 8.

**Prerequisite:** Step 0 (skeleton), Step 10 (schemas + config), Step 20 (bandit + storage_ddb), Step 60 (RAG core), Step 70 (guardrails). Terraform must have created both DynamoDB tables.

---

## Goal

Serve the RAG pipeline via HTTP endpoints and record feedback for bandit learning. `/health` exists; add `/chat` and `/feedback`.

---

## Infrastructure / Terraform / AWS Requirements

| Category | Requirement |
|----------|-------------|
| **Terraform** | Add `rag_interactions` table if not present. Current `dynamodb.tf` only has `rag_bandit_stats`. |
| **DynamoDB** | `rag_interactions` table: partition key `request_id` (string); billing PAY_PER_REQUEST. |
| **Env vars** | `DDB_INTERACTIONS_TABLE` (default `rag_interactions`) — already in config; must match Terraform. |
| **IAM** | ECS task role / Lambda execution role needs DynamoDB PutItem, GetItem, UpdateItem on both tables. |

### Terraform Change Required

Add to `infra/terraform/dynamodb.tf`:

```hcl
resource "aws_dynamodb_table" "interactions" {
  name         = var.interactions_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "request_id"

  attribute {
    name = "request_id"
    type = "S"
  }
}
```

Add to `variables.tf`:

```hcl
variable "interactions_table_name" {
  description = "DynamoDB table name for interaction logs"
  type        = string
  default     = "rag_interactions"
}
```

Add to `outputs.tf`:

```hcl
output "interactions_table_name" {
  description = "DynamoDB table name for DDB_INTERACTIONS_TABLE env var"
  value       = aws_dynamodb_table.interactions.name
}
```

Run `terraform plan` and `terraform apply` before step execution.

---

## Design Decisions

| Decision | Choice |
|----------|--------|
| Request ID | UUID4 per `/chat` request; returned in response and used for `/feedback` |
| Interaction record | Create on `/chat`; update reward on `/feedback` |
| Logging | Structured JSON logs with `request_id`, `arm_id`, `latency_ms`; do NOT log raw prompt/answer by default |
| Error handling | Return 4xx/5xx with appropriate status; log errors with request_id |

---

## API Contract

### GET /health (existing)

- Response: `{"status": "ok"}`

### POST /chat

- **Request body:** `ChatRequest` (session_id, question, max_tokens?, temperature?)
- **Response:** `ChatResponse` (request_id, answer, citations, arm_id, retrieval, latency_ms)
- **Flow:**
  1. Generate `request_id` (UUID4)
  2. Start timer
  3. `get_arm_stats()` → `select_arm(stats)` → `get_arm_config(arm_id)`
  4. `rag_answer(question, arm_config, max_tokens=..., temperature=...)`
  5. `create_interaction(request_id, session_id, question, arm_id, retrieved, latency_ms)`
  6. Return `ChatResponse`

### POST /feedback

- **Request body:** `FeedbackRequest` (request_id, reward: 0 | 1)
- **Response:** `FeedbackResponse` (ok: true)
- **Flow:**
  1. Validate `reward` is 0 or 1 (Pydantic enforces)
  2. `set_interaction_reward(request_id, reward)`
  3. Get interaction to read `arm_id` (if needed)
  4. `update_arm(arm_id, reward)` (bandit stats)
  5. Return `{"ok": true}`

---

## DynamoDB: rag_interactions Schema

From [jd_hints.md](jd_hints.md):

| Attribute | Type | Notes |
|-----------|------|-------|
| request_id | S (PK) | UUID4 |
| session_id | S | From ChatRequest |
| question | S | From ChatRequest |
| arm_id | S | Selected arm (A/B/C/D) |
| retrieved | L | List of {doc_id, chunk_id, score} |
| latency_ms | N | Integer |
| reward | N | Nullable until feedback; 0 or 1 after |
| created_at | S | ISO timestamp |

---

## Files to Create / Modify

| Action | File | Purpose |
|--------|------|---------|
| Modify | `infra/terraform/dynamodb.tf` | Add `rag_interactions` table |
| Modify | `infra/terraform/variables.tf` | Add `interactions_table_name` |
| Modify | `infra/terraform/outputs.tf` | Add interactions table name output |
| Modify | `service/storage_ddb.py` | Add `create_interaction`, `set_interaction_reward`, `get_interaction` (for arm_id on feedback) |
| Create | `service/logging.py` | Structured logging (request_id, arm_id, latency_ms); no raw prompt/answer |
| Modify | `service/main.py` | Add POST /chat, POST /feedback; wire bandit, rag, storage |
| Create | `tests/test_chat_endpoint.py` | API tests for /chat (mock RAG, bandit, storage) |
| Create | `tests/test_feedback_endpoint.py` | API tests for /feedback |
| Modify | `planning/000_rag_service_skeleton.md` | Add `80_` to naming convention |

---

## Execution Plan (Detailed)

### 1. Terraform: Add rag_interactions Table

- Add `aws_dynamodb_table.interactions` to `dynamodb.tf`
- Add `interactions_table_name` variable (default `rag_interactions`)
- Add output `interactions_table_name`
- Run `terraform plan` and `terraform apply`
- Verify table exists in AWS

### 2. Config: Ensure DDB_INTERACTIONS_TABLE

- Confirm `common/config.py` has `ddb_interactions_table` (from existing .env.example)
- No change if already present

### 3. storage_ddb.py: Interaction Functions

```python
def create_interaction(
    request_id: str,
    session_id: str,
    question: str,
    arm_id: str,
    retrieved: list[dict],  # [{doc_id, chunk_id, score}]
    latency_ms: int,
) -> None:
    """Write interaction record to rag_interactions table.
    retrieved: compact list of {doc_id, chunk_id, score}."""

def get_interaction(request_id: str) -> dict | None:
    """Read interaction by request_id. Returns item or None."""

def set_interaction_reward(request_id: str, reward: Literal[0, 1]) -> None:
    """Update interaction record with reward (0 or 1)."""
```

- Use `settings.ddb_interactions_table`
- DynamoDB: store `retrieved` as list of maps; `reward` initially absent (or null)

### 4. service/logging.py

```python
import logging
import json

def log_chat(request_id: str, arm_id: str, latency_ms: int, **kwargs) -> None:
    """Structured log for /chat. Do not log prompt/answer by default."""
    # JSON log line: {"event": "chat", "request_id": ..., "arm_id": ..., "latency_ms": ...}

def log_feedback(request_id: str, arm_id: str, reward: int) -> None:
    """Structured log for /feedback."""
```

- Use `logging.info` with JSON-serializable dict
- Avoid `question`, `answer` in default logs (cost/safety)

### 5. service/main.py: /chat Endpoint

- Parse `ChatRequest` body
- Generate `request_id = str(uuid.uuid4())`
- Start `time.perf_counter()`
- `stats = get_arm_stats()`; `arm_id = select_arm(stats)`; `arm_config = get_arm_config(arm_id)`
- Call `rag_answer(question, arm_config, max_tokens=..., temperature=...)`
- Compute `latency_ms = int((perf_counter() - start) * 1000)`
- Build `retrieved` from `rag_answer` result (doc_id, chunk_id, score from chunks)
- `create_interaction(request_id, session_id, question, arm_id, retrieved, latency_ms)`
- Build `ChatResponse` (request_id, answer, citations, arm_id, retrieval, latency_ms)
- `log_chat(request_id, arm_id, latency_ms)`
- Return response

### 6. service/main.py: /feedback Endpoint

- Parse `FeedbackRequest` body
- `item = get_interaction(request_id)`; if None, return 404
- `arm_id = item["arm_id"]`
- `set_interaction_reward(request_id, reward)`
- `update_arm(arm_id, reward)`
- `log_feedback(request_id, arm_id, reward)`
- Return `{"ok": True}`

### 7. Tests

- **test_chat_endpoint.py:** Use `TestClient`; mock `get_arm_stats`, `select_arm`, `rag_answer`, `create_interaction`. Assert ChatResponse shape, request_id present, citations, arm_id.
- **test_feedback_endpoint.py:** Mock `get_interaction`, `set_interaction_reward`, `update_arm`. Assert 200 and `{"ok": true}`. Test 404 when request_id not found.

### 8. Update Planning Convention

- Add `80_` – FastAPI endpoints (/chat, /feedback) to `000_rag_service_skeleton.md`

---

## Acceptance Criteria

- [ ] `GET /health` returns `{"status": "ok"}` (already true)
- [ ] `POST /chat` accepts `ChatRequest`, returns `ChatResponse` with request_id, answer, citations, arm_id, latency_ms
- [ ] `POST /chat` writes interaction record to DynamoDB
- [ ] `POST /feedback` accepts `FeedbackRequest`, updates interaction reward and bandit stats, returns `{"ok": true}`
- [ ] Structured logging includes request_id, arm_id, latency; no raw prompt/answer by default
- [ ] Terraform creates `rag_interactions` table
- [ ] **Project builds:** `docker build -f service/Dockerfile -t rag-service .` succeeds
- [ ] **All tests pass:** `pytest` (full suite) passes

---

## Integration Notes

- Step 9 (interaction logging model) may extend the interaction record schema (e.g. answer_hash, more fields). Step 80 implements the minimal schema needed for /chat and /feedback.
- Citation model: `Citation` has `snippet` max_length=200; ensure `rag_answer` output matches before building `ChatResponse`.
