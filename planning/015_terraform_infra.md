# Terraform Infra (AWS Resources)

**Prerequisite:** Step 0 (repo bootstrap) and Step 10 (schemas + config). AWS credentials configured (e.g. `aws configure` or env vars). AWS MCP optional for validation.

---

## Goal

Terraform-managed AWS infrastructure. DynamoDB tables provisioned via Terraform and referenced by the RAG service.

## Files to Create

| File | Purpose |
|------|---------|
| [infra/terraform/main.tf](infra/terraform/main.tf) | AWS provider, backend (local or s3) |
| [infra/terraform/dynamodb.tf](infra/terraform/dynamodb.tf) | `rag_bandit_stats` table (optionally `rag_interactions`) |
| [infra/terraform/variables.tf](infra/terraform/variables.tf) | region, table names |
| [infra/terraform/outputs.tf](infra/terraform/outputs.tf) | table names/ARNs for reference |
| [infra/README_infra.md](infra/README_infra.md) | How to run `terraform init`, `plan`, `apply` |

---

## DynamoDB: rag_bandit_stats

- **Partition key:** `arm_id` (string)
- **Billing:** PAY_PER_REQUEST (on-demand)
- **Attributes:** wins, losses, updated_at are item attributes (no schema required; DynamoDB is schemaless for non-key attributes)

## DynamoDB: rag_interactions (optional)

- Create in same Terraform module if desired; partition key `request_id` (string).
- Can be added in a later step when interaction logging is implemented.

---

## Acceptance Criteria

- `terraform init` succeeds in `infra/terraform/`
- `terraform plan` succeeds
- `terraform apply` creates `rag_bandit_stats` table
- Table has partition key `arm_id` (string), billing mode PAY_PER_REQUEST
- Outputs include table name for `.env` (`DDB_STATS_TABLE`)

---

## Dependencies

- Terraform installed locally (or in CI)

---

Next: [016_terraform_apply_verify.md](016_terraform_apply_verify.md) – apply and verify table exists.
