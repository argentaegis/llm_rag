# Minimal Infra Notes (enough for interview)

**Extracted from:** [llm_plan.md](llm_plan.md) Step 11.

**Prerequisite:** Steps 015 (Terraform infra), 030 (OpenSearch), 020 (bandit + DynamoDB). Infra is provisioned; this step documents the story.

---

## Goal

Even if you don't fully automate infra, have a clear story. Document how to provision required AWS resources and IAM permissions.

---

## Acceptance Criteria

- [x] Document how to provision:
  - OpenSearch Serverless collection/index
  - DynamoDB tables (rag_bandit_stats, rag_interactions)
  - ECS service + task role permissions (optional)
  - Bedrock permissions
- [x] Include a short manual setup checklist
- [x] Optional: Terraform/CDK outline (we use Terraform in infra/terraform/)

---

## Files to Create / Modify

| Action | File | Purpose |
|--------|------|---------|
| Modify | `infra/README_infra.md` | Ensure full infra story and IAM permissions |
| Existing | `infra/terraform/` | DynamoDB, OpenSearch Serverless, variables, outputs |

---

## Infrastructure Overview (Current State)

| Resource | Terraform | Purpose |
|----------|-----------|---------|
| DynamoDB `rag_bandit_stats` | dynamodb.tf | Thompson Sampling win/loss counts per arm |
| DynamoDB `rag_interactions` | dynamodb.tf | Interaction logs (request_id, session_id, question, arm_id, retrieved, latency_ms, reward) |
| OpenSearch Serverless | opensearch.tf | Vector collection (VECTORSEARCH, Titan V2 512 dims) |
| Encryption, network, data access policies | opensearch.tf | Required for OpenSearch Serverless |

---

## IAM Permissions Required

| Service | Permission | Used by |
|---------|------------|---------|
| Bedrock | `bedrock:InvokeModel` | LLM generation (Claude), embeddings (Titan V2) |
| DynamoDB | `dynamodb:GetItem`, `PutItem`, `UpdateItem`, `BatchGetItem`, `Scan` | Bandit stats, interaction logs |
| OpenSearch Serverless | Data access policy (Principal = caller) | Vector search, bulk upsert |
| (Optional) CloudWatch | Logs write | ECS/Fargate task logs |

---

## Manual Setup Checklist

1. Apply Terraform: `cd infra/terraform && terraform init && terraform apply`
2. Set `.env`: `DDB_STATS_TABLE`, `DDB_INTERACTIONS_TABLE`, `OPENSEARCH_ENDPOINT` from `terraform output`
3. Add `BEDROCK_MODEL_ID`, `BEDROCK_EMBED_MODEL_ID` (Bedrock model/inference profile IDs)
4. Ensure AWS credentials (env or `~/.aws`) for boto3
5. Create OpenSearch index (ingest pipeline or `_ensure_index` does this on first upsert/search)
