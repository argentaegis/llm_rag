# Infrastructure (Terraform)

AWS resources for the RAG service. Local-first defaults; override for deployed env when needed.

## Prerequisites

- Terraform >= 1.0 installed
- AWS credentials configured (`aws configure` or `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`)

## Local (defaults)

```bash
cd infra/terraform
terraform init
terraform plan
terraform apply
```

Defaults create:
- DynamoDB table `rag_bandit_stats` in `us-east-1` (PAY_PER_REQUEST)
- Partition key `arm_id` (string)
- OpenSearch Serverless collection `rag-vector` (VECTORSEARCH, Titan V2 512 dims)
- Encryption, network, and data access policies

Set in `.env`:
```
DDB_STATS_TABLE=rag_bandit_stats
OPENSEARCH_ENDPOINT=<from terraform output opensearch_collection_endpoint>
```

## Verify

After apply:
```bash
terraform output opensearch_collection_endpoint
terraform output bandit_stats_table_name
```

## Deployed environment (optional)

Override variables via:
- `terraform apply -var="stats_table_name=rag_bandit_stats_prod" -var="aws_region=us-west-2"`
- Or copy `terraform.tfvars.example` to `terraform.tfvars` and edit (terraform.tfvars is gitignored)
- Or set `TF_VAR_*` env vars
