"""Bedrock LLM generation for RAG (Claude 3)."""

import json
import time

import boto3

from common.config import settings

BEDROCK_LLM_NOT_CONFIGURED_MSG = (
    "Bedrock LLM not configured: BEDROCK_MODEL_ID is empty"
)
MAX_RETRIES = 2
TIMEOUT_SECONDS = 60


def generate(prompt: str, max_tokens: int = 600, temperature: float = 0.2) -> str:
    """Invoke Bedrock Claude 3 model to generate a response.

    Args:
        prompt: Full prompt text.
        max_tokens: Maximum tokens to generate.
        temperature: Sampling temperature (0.0–1.0).

    Returns:
        Generated text.

    Raises:
        RuntimeError: If BEDROCK_MODEL_ID is not configured.
    """
    if not settings.bedrock_model_id:
        raise RuntimeError(BEDROCK_LLM_NOT_CONFIGURED_MSG)

    client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    body = json.dumps(
        {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [
                {"role": "user", "content": [{"type": "text", "text": prompt}]}
            ],
        }
    )

    last_error = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            start = time.monotonic()
            resp = client.invoke_model(
                modelId=settings.bedrock_model_id,
                body=body,
                contentType="application/json",
            )
            elapsed = time.monotonic() - start
            if elapsed > TIMEOUT_SECONDS:
                raise TimeoutError(f"Request took {elapsed:.1f}s (timeout {TIMEOUT_SECONDS}s)")
            data = json.loads(resp["body"].read())
            content = data.get("content", [])
            if not content:
                return ""
            text_block = next((c for c in content if c.get("type") == "text"), None)
            return text_block.get("text", "") if text_block else ""
        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES:
                time.sleep(2**attempt)  # exponential backoff
            else:
                raise last_error
    raise last_error  # unreachable but satisfies type checker
