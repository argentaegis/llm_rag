"""Bedrock Titan V2 embeddings (512 dimensions)."""

import json

import boto3

from service.config import settings

BEDROCK_NOT_CONFIGURED_MSG = "Bedrock embeddings not configured: BEDROCK_EMBED_MODEL_ID is empty or invalid"
DEFAULT_DIMENSIONS = 512
BATCH_SIZE = 25


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed texts via Bedrock Titan V2. Returns 512-dim vectors.
    Raises RuntimeError if BEDROCK_EMBED_MODEL_ID is empty."""
    if not settings.bedrock_embed_model_id:
        raise RuntimeError(BEDROCK_NOT_CONFIGURED_MSG)
    if not texts:
        return []
    client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    model_id = settings.bedrock_embed_model_id
    result = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        for text in batch:
            body = json.dumps(
                {
                    "inputText": text,
                    "dimensions": DEFAULT_DIMENSIONS,
                }
            )
            resp = client.invoke_model(modelId=model_id, body=body)
            data = json.loads(resp["body"].read())
            vec = data.get("embedding") or data.get("embeddingsByType", {}).get("float", [])
            result.append(vec)
    return result
