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

variable "interactions_table_name" {
  description = "DynamoDB table name for interaction logs"
  type        = string
  default     = "rag_interactions"
}

variable "opensearch_collection_name" {
  description = "OpenSearch Serverless collection name"
  type        = string
  default     = "rag-vector"
}

variable "opensearch_index_name" {
  description = "Default vector index name"
  type        = string
  default     = "rag-chunks"
}

variable "opensearch_vector_dimension" {
  description = "Vector dimension (Titan V2 = 512)"
  type        = number
  default     = 512
}
