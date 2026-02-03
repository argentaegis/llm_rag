resource "aws_dynamodb_table" "bandit_stats" {
  name         = var.stats_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "arm_id"

  attribute {
    name = "arm_id"
    type = "S"
  }
}
