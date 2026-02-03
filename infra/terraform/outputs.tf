output "bandit_stats_table_name" {
  description = "DynamoDB table name for DDB_STATS_TABLE env var"
  value       = aws_dynamodb_table.bandit_stats.name
}

output "bandit_stats_table_arn" {
  description = "ARN of the bandit stats table"
  value       = aws_dynamodb_table.bandit_stats.arn
}
