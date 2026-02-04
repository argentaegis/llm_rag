resource "aws_dynamodb_table" "bandit_stats" {
  name         = var.stats_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "arm_id"

  attribute {
    name = "arm_id"
    type = "S"
  }
}

resource "aws_dynamodb_table" "interactions" {
  name         = var.interactions_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "request_id"

  attribute {
    name = "request_id"
    type = "S"
  }
}
