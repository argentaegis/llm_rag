"""DynamoDB storage for bandit stats."""

from datetime import datetime, timezone
from typing import Literal

import boto3

from service.bandit import ARM_CONFIGS
from service.config import settings


def _get_table():
    """Get DynamoDB Table for bandit stats."""
    dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    return dynamodb.Table(settings.ddb_stats_table)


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
