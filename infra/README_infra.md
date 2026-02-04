# Infrastructure

AWS resources for the RAG service. Terraform in `terraform/` provisions DynamoDB and OpenSearch Serverless. Bedrock and (optionally) ECS/CloudWatch are configured outside Terraform.

## Prerequisites

- Terraform >= 1.0 installed
- AWS credentials configured (`aws configure` or `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`)

---

## How to provision

### OpenSearch Serverless collection/index

Terraform creates the OpenSearch Serverless collection (`rag-vector`, type VECTORSEARCH). The index (e.g. `rag-chunks`) is created on first use: the ingest pipeline or RAG service's `_ensure_index` creates it when upserting or searching.

| Terraform resource | Purpose |
|--------------------|---------|
| `aws_opensearchserverless_security_policy.encryption` | Encryption at rest (AWSOwnedKey) |
| `aws_opensearchserverless_collection.rag` | VECTORSEARCH collection (Titan V2 512 dims) |
| `aws_opensearchserverless_security_policy.network` | AllowFromPublic for access |
| `aws_opensearchserverless_access_policy.data` | Data access (Principal = caller) |

### DynamoDB tables

| Table | Partition key | Purpose |
|-------|---------------|---------|
| `rag_bandit_stats` | `arm_id` | Thompson Sampling win/loss counts per arm |
| `rag_interactions` | `request_id` | Interaction logs (session_id, question, arm_id, retrieved, latency_ms, reward) |

Both use PAY_PER_REQUEST billing.

### ECS service + task role (optional)

For production deployment, run the RAG service in ECS/Fargate. The task role needs the IAM permissions below. Terraform does not provision ECS in this repo; add an ECS task definition and service in your deployment pipeline.

### Bedrock

Bedrock is not provisioned by Terraform. Ensure your AWS account has access to:

- **Claude** (or inference profile) for LLM generation
- **Titan Text Embeddings V2** for embeddings (512 dims)

IAM must allow `bedrock:InvokeModel`. See IAM permissions table below.

---

## IAM permissions required

| Service | Permission | Used by |
|---------|------------|---------|
| Bedrock | `bedrock:InvokeModel` | LLM generation (Claude), embeddings (Titan V2) |
| DynamoDB | `dynamodb:GetItem`, `PutItem`, `UpdateItem`, `BatchGetItem`, `Scan` | Bandit stats, interaction logs |
| OpenSearch Serverless | Data access policy (Principal = caller) | Vector search, bulk upsert |
| (Optional) CloudWatch | Logs write | ECS/Fargate task logs |

---

## Manual setup checklist

1. **Apply Terraform**
   ```bash
   cd infra/terraform
   terraform init
   terraform apply
   ```

2. **Set `.env`** from Terraform outputs:
   ```bash
   terraform output opensearch_collection_endpoint
   terraform output bandit_stats_table_name
   terraform output interactions_table_name
   ```
   Add:
   ```
   DDB_STATS_TABLE=rag_bandit_stats
   DDB_INTERACTIONS_TABLE=rag_interactions
   OPENSEARCH_ENDPOINT=<opensearch_collection_endpoint without https://>
   ```

3. **Add Bedrock model IDs** (not in Terraform output):
   ```
   BEDROCK_MODEL_ID=<Claude inference profile or model ID>
   BEDROCK_EMBED_MODEL_ID=<Titan Text Embeddings V2 model ID>
   ```

4. **Ensure AWS credentials** are available for boto3 (env or `~/.aws`).

5. **Create OpenSearch index** — ingest pipeline or `_ensure_index` creates it on first upsert/search.

---

## Terraform usage (infra/terraform/)

```bash
cd infra/terraform
terraform init
terraform plan
terraform apply
```

### Outputs

| Output | Use for |
|--------|---------|
| `opensearch_collection_endpoint` | `OPENSEARCH_ENDPOINT` (strip `https://` if present) |
| `bandit_stats_table_name` | `DDB_STATS_TABLE` |
| `interactions_table_name` | `DDB_INTERACTIONS_TABLE` |

### Variables (defaults)

- `aws_region` = `us-east-1`
- `stats_table_name` = `rag_bandit_stats`
- `interactions_table_name` = `rag_interactions`
- `opensearch_collection_name` = `rag-vector`
- `opensearch_index_name` = `rag-chunks`
- `opensearch_vector_dimension` = `512`

Override via `-var`, `terraform.tfvars` (gitignored), or `TF_VAR_*` env vars.
