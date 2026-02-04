"""Structured logging for RAG service.

Logs request_id, arm_id, latency_ms. Does not log raw prompt/answer by default.
"""

import json
import logging

logger = logging.getLogger(__name__)


def log_chat(request_id: str, arm_id: str, latency_ms: int, **kwargs) -> None:
    """Structured log for /chat. Do not log prompt/answer by default."""
    payload = {
        "event": "chat",
        "request_id": request_id,
        "arm_id": arm_id,
        "latency_ms": latency_ms,
        **kwargs,
    }
    logger.info(json.dumps(payload))


def log_feedback(request_id: str, arm_id: str, reward: int, **kwargs) -> None:
    """Structured log for /feedback."""
    payload = {
        "event": "feedback",
        "request_id": request_id,
        "arm_id": arm_id,
        "reward": reward,
        **kwargs,
    }
    logger.info(json.dumps(payload))
