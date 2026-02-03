variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "stats_table_name" {
  description = "DynamoDB table name for bandit stats"
  type        = string
  default     = "rag_bandit_stats"
}
