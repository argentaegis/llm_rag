"""DynamoDB storage for bandit stats and interaction logs."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

import boto3

from service.bandit import ARM_CONFIGS
from common.config import settings


def _get_stats_table():
    """Get DynamoDB Table for bandit stats."""
    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.ddb_stats_table)


def _get_interactions_table():
    """Get DynamoDB Table for interaction logs."""
    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.ddb_interactions_table)


def _get_table():
    """Get DynamoDB Table for bandit stats (alias for backward compat)."""
    return _get_stats_table()


def get_arm_stats() -> dict[str, dict]:
    """Read all arms from DynamoDB. Return {arm_id: {wins, losses}}.
    If arm record doesn't exist, treat as wins=0, losses=0."""
    table = _get_table()
    result: dict[str, dict] = {}
    for arm_id in ARM_CONFIGS:
        resp = table.get_item(Key={"arm_id": arm_id})
        item = resp.get("Item")
        if item:
            result[arm_id] = {
                "wins": int(item.get("wins", 0)),
                "losses": int(item.get("losses", 0)),
            }
        else:
            result[arm_id] = {"wins": 0, "losses": 0}
    return result


def update_arm(arm_id: str, reward: Literal[0, 1]) -> None:
    """Increment wins (reward=1) or losses (reward=0).
    If arm record doesn't exist, create with wins=0, losses=0 first."""
    table = _get_table()
    now = datetime.now(timezone.utc).isoformat()
    if reward == 1:
        table.update_item(
            Key={"arm_id": arm_id},
            UpdateExpression="SET wins = if_not_exists(wins, :z) + :inc, losses = if_not_exists(losses, :z), updated_at = :now",
            ExpressionAttributeValues={":z": 0, ":inc": 1, ":now": now},
        )
    else:
        table.update_item(
            Key={"arm_id": arm_id},
            UpdateExpression="SET wins = if_not_exists(wins, :z), losses = if_not_exists(losses, :z) + :inc, updated_at = :now",
            ExpressionAttributeValues={":z": 0, ":inc": 1, ":now": now},
        )


# --- Interaction storage ---


def create_interaction(
    request_id: str,
    session_id: str,
    question: str,
    arm_id: str,
    retrieved: list[dict],
    latency_ms: int,
) -> None:
    """Write interaction record to rag_interactions table.
    retrieved: compact list of {doc_id, chunk_id, score}.
    Converts float scores to Decimal for DynamoDB."""
    table = _get_interactions_table()
    now = datetime.now(timezone.utc).isoformat()
    # DynamoDB does not support float; convert scores to Decimal
    retrieved_ddb = [
        {
            "doc_id": r["doc_id"],
            "chunk_id": r["chunk_id"],
            "score": Decimal(str(r.get("score", 0))),
        }
        for r in retrieved
    ]
    item = {
        "request_id": request_id,
        "session_id": session_id,
        "question": question,
        "arm_id": arm_id,
        "retrieved": retrieved_ddb,
        "latency_ms": latency_ms,
        "created_at": now,
    }
    table.put_item(Item=item)


def get_interaction(request_id: str) -> dict | None:
    """Read interaction by request_id. Returns item or None."""
    table = _get_interactions_table()
    resp = table.get_item(Key={"request_id": request_id})
    return resp.get("Item")


def set_interaction_reward(request_id: str, reward: Literal[0, 1]) -> None:
    """Update interaction record with reward (0 or 1)."""
    table = _get_interactions_table()
    table.update_item(
        Key={"request_id": request_id},
        UpdateExpression="SET reward = :r",
        ExpressionAttributeValues={":r": reward},
    )
