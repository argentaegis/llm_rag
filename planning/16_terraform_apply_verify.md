# Terraform Apply and Verify

**Prerequisite:** Step 15 (Terraform infra) complete. AWS credentials configured.

---

## Goal

Apply Terraform to create the DynamoDB table and verify it exists in AWS.

## Steps

1. `cd infra/terraform && terraform apply -auto-approve` (or `terraform apply` with manual confirmation)
2. Verify: `terraform output bandit_stats_table_name` returns `rag_bandit_stats`
3. Verify: `aws dynamodb describe-table --table-name rag_bandit_stats` succeeds (or equivalent AWS CLI/MCP check)

## Acceptance Criteria

- `terraform apply` completes successfully
- Output `bandit_stats_table_name` = `rag_bandit_stats`
- Table exists in AWS (describe-table returns table with correct partition key and billing mode)

## Env

After apply, `.env` should have `DDB_STATS_TABLE=rag_bandit_stats` for Step 20.
