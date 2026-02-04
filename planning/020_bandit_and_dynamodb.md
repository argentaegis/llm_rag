# Bandit Selection + Stats Persistence (DynamoDB)

**Prerequisite:** Step 0 (repo bootstrap), Step 10 (schemas + config), and **Step 15 (Terraform infra)** complete. Terraform must have created the `rag_bandit_stats` DynamoDB table. Config provides `DDB_STATS_TABLE` (must match Terraform output/table name).

---

## Goal

Thompson Sampling across 4 arms with persistent win/loss counts in DynamoDB.

## Infrastructure (Terraform)

- AWS resources are created and managed via Terraform in `infra/terraform/`.
- Execute [015_terraform_infra.md](015_terraform_infra.md) before this step.
- Table name `rag_bandit_stats` is defined in Terraform; set `DDB_STATS_TABLE=rag_bandit_stats` in `.env` (or match Terraform output).

## Files to Create

| File | Purpose |
|------|---------|
| [service/bandit.py](service/bandit.py) | Thompson Sampling logic, arm configs, select_arm |
| [service/storage_ddb.py](service/storage_ddb.py) | DynamoDB access for get_arm_stats, update_arm |

---

## Arm Configs (from [jd_hints.md](jd_hints.md))

Fixed 4 arms:

| arm_id | top_k | prompt_variant |
|--------|-------|----------------|
| A | 4 | A |
| B | 4 | B |
| C | 8 | A |
| D | 8 | B |

---

## DynamoDB Table: rag_bandit_stats

Created by Terraform (see [015_terraform_infra.md](015_terraform_infra.md)). Schema:

- **Partition key:** `arm_id` (string)
- **Attributes:** `wins` (int), `losses` (int), `updated_at` (ISO string)
- Table name from `settings.ddb_stats_table` (env `DDB_STATS_TABLE`)

---

## bandit.py Design

```python
ARM_CONFIGS: dict[str, dict]  # arm_id -> {top_k, prompt_variant}

def select_arm(stats: dict[str, dict]) -> str:
    """Sample Beta(1+wins, 1+losses) per arm, return argmax arm_id."""

def get_arm_config(arm_id: str) -> dict:
    """Return {top_k, prompt_variant} for arm."""
```

- `stats` shape: `{arm_id: {"wins": int, "losses": int}}`
- Thompson Sampling: for each arm, posterior `Beta(1 + wins, 1 + losses)`; sample p_i; choose `argmax(p_i)`
- Use `random.betavariate` or `numpy.random.beta` (add scipy/numpy if needed; stdlib `random.betavariate` avoids extra deps)

---

## storage_ddb.py Design

```python
def get_arm_stats() -> dict[str, dict]:
    """Read all arms from DynamoDB. Return {arm_id: {wins, losses}}.
    If arm record doesn't exist, treat as wins=0, losses=0."""

def update_arm(arm_id: str, reward: Literal[0, 1]) -> None:
    """Increment wins (reward=1) or losses (reward=0).
    If arm record doesn't exist, create with wins=0, losses=0 first."""
```

- Use `settings.ddb_stats_table`, `settings.aws_region`
- Use boto3 DynamoDB client; inject or create from settings
- For `update_arm`: use conditional put or get-then-update; ensure missing arm is created before increment

---

## Acceptance Criteria

- Terraform apply has been run; `rag_bandit_stats` table exists in AWS.
- `DDB_STATS_TABLE` in config matches the Terraform-provisioned table name.
- Unit tests can:
  - initialize arms if missing (mock DynamoDB returns empty; update_arm creates record)
  - choose an arm (select_arm returns one of A,B,C,D given stats)
  - update win/loss (update_arm increments correctly; mock DynamoDB)
- No AWS credentials needed for tests (mock boto3)

---

## Reasoning

- **Thompson Sampling:** Simple, effective for 4 arms with binary feedback. Beta posterior balances exploration/exploitation.
- **Separate storage_ddb:** Keeps bandit logic pure and testable; DynamoDB access isolated for easy mocking.
- **Create-if-missing:** Ensures new deployments or fresh tables bootstrap arms on first feedback.

---

## Dependencies

- boto3 (already in [pyproject.toml](pyproject.toml))
- Python stdlib `random.betavariate` for Beta sampling (no new deps)
