output "bandit_stats_table_name" {
  description = "DynamoDB table name for DDB_STATS_TABLE env var"
  value       = aws_dynamodb_table.bandit_stats.name
}

output "bandit_stats_table_arn" {
  description = "ARN of the bandit stats table"
  value       = aws_dynamodb_table.bandit_stats.arn
}

output "interactions_table_name" {
  description = "DynamoDB table name for DDB_INTERACTIONS_TABLE env var"
  value       = aws_dynamodb_table.interactions.name
}

output "opensearch_collection_endpoint" {
  description = "OpenSearch Serverless collection endpoint for OPENSEARCH_ENDPOINT"
  value       = replace(aws_opensearchserverless_collection.rag.collection_endpoint, "https://", "")
}
