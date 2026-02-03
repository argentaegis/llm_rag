# OpenSearch Serverless for RAG vector search (Titan Text Embeddings V2, 512 dims)
# Order: encryption -> collection -> network -> data access

resource "aws_opensearchserverless_security_policy" "encryption" {
  name = "${var.opensearch_collection_name}-encryption"
  type = "encryption"
  policy = jsonencode({
    Rules = [
      {
        ResourceType = "collection"
        Resource     = ["collection/${var.opensearch_collection_name}"]
      }
    ]
    AWSOwnedKey = true
  })
}

resource "aws_opensearchserverless_collection" "rag" {
  name = var.opensearch_collection_name
  type = "VECTORSEARCH"

  depends_on = [aws_opensearchserverless_security_policy.encryption]
}

resource "aws_opensearchserverless_security_policy" "network" {
  name = "${var.opensearch_collection_name}-network"
  type = "network"
  policy = jsonencode([
    {
      Rules = [
        {
          ResourceType = "collection"
          Resource     = ["collection/${var.opensearch_collection_name}"]
        },
        {
          ResourceType = "dashboard"
          Resource     = ["collection/${var.opensearch_collection_name}"]
        }
      ]
      AllowFromPublic = true
    }
  ])

  depends_on = [aws_opensearchserverless_collection.rag]
}

data "aws_caller_identity" "current" {}

resource "aws_opensearchserverless_access_policy" "data" {
  name        = "${var.opensearch_collection_name}-data"
  type        = "data"
  description = "RAG service data access"
  policy = jsonencode([
    {
      Rules = [
        {
          ResourceType = "index"
          Resource     = ["index/${var.opensearch_collection_name}/*"]
          Permission   = ["aoss:*"]
        },
        {
          ResourceType = "collection"
          Resource     = ["collection/${var.opensearch_collection_name}"]
          Permission   = ["aoss:*"]
        }
      ]
      Principal = [data.aws_caller_identity.current.arn]
    }
  ])

  depends_on = [aws_opensearchserverless_collection.rag]
}
