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

Set in `.env`:
```
DDB_STATS_TABLE=rag_bandit_stats
```

## Deployed environment (optional)

Override variables via:
- `terraform apply -var="stats_table_name=rag_bandit_stats_prod" -var="aws_region=us-west-2"`
- Or copy `terraform.tfvars.example` to `terraform.tfvars` and edit (terraform.tfvars is gitignored)
- Or set `TF_VAR_stats_table_name` and `TF_VAR_aws_region` env vars

Output `bandit_stats_table_name` shows the created table name for your `.env`.
