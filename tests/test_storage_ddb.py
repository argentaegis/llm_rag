"""Tests for DynamoDB storage (bandit stats and interaction logs)."""

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from service.storage_ddb import (
    create_interaction,
    get_arm_stats,
    get_interaction,
    set_interaction_reward,
    update_arm,
)


@patch("service.storage_ddb._get_table")
def test_get_arm_stats_returns_defaults_when_empty(mock_get_table):
    """Empty table returns wins=0, losses=0 for all arms."""
    table = MagicMock()
    table.get_item.side_effect = lambda Key: {"Item": None}
    mock_get_table.return_value = table

    stats = get_arm_stats()
    assert stats == {
        "A": {"wins": 0, "losses": 0},
        "B": {"wins": 0, "losses": 0},
        "C": {"wins": 0, "losses": 0},
        "D": {"wins": 0, "losses": 0},
    }


@patch("service.storage_ddb._get_table")
def test_get_arm_stats_returns_stored_values(mock_get_table):
    """Stored items return correct wins/losses."""
    def get_item_side_effect(Key):
        if Key["arm_id"] == "A":
            return {"Item": {"arm_id": "A", "wins": 10, "losses": 2}}
        return {"Item": None}

    table = MagicMock()
    table.get_item.side_effect = get_item_side_effect
    mock_get_table.return_value = table

    stats = get_arm_stats()
    assert stats["A"] == {"wins": 10, "losses": 2}
    assert stats["B"] == {"wins": 0, "losses": 0}


@patch("service.storage_ddb._get_table")
def test_update_arm_increments_wins(mock_get_table):
    """update_arm(arm_id, 1) increments wins."""
    table = MagicMock()
    mock_get_table.return_value = table

    update_arm("A", 1)

    table.update_item.assert_called_once()
    call_kw = table.update_item.call_args[1]
    assert ":inc" in call_kw["ExpressionAttributeValues"]
    assert call_kw["ExpressionAttributeValues"][":inc"] == 1
    assert "wins = if_not_exists(wins" in call_kw["UpdateExpression"]
    assert "+ :inc" in call_kw["UpdateExpression"]


@patch("service.storage_ddb._get_table")
def test_update_arm_increments_losses(mock_get_table):
    """update_arm(arm_id, 0) increments losses."""
    table = MagicMock()
    mock_get_table.return_value = table

    update_arm("B", 0)

    table.update_item.assert_called_once()
    call_kw = table.update_item.call_args[1]
    assert ":inc" in call_kw["ExpressionAttributeValues"]
    assert call_kw["ExpressionAttributeValues"][":inc"] == 1
    assert "losses = if_not_exists(losses" in call_kw["UpdateExpression"]


# --- Interaction storage tests ---


@patch("service.storage_ddb._get_interactions_table")
def test_create_interaction_writes_required_fields(mock_get_interactions_table):
    """create_interaction puts Item with request_id, session_id, question, arm_id, retrieved, latency_ms, created_at."""
    table = MagicMock()
    mock_get_interactions_table.return_value = table

    create_interaction(
        request_id="req-1",
        session_id="sess-1",
        question="What is X?",
        arm_id="A",
        retrieved=[{"doc_id": "d1", "chunk_id": "c1", "score": 0.9}],
        latency_ms=150,
    )

    table.put_item.assert_called_once()
    item = table.put_item.call_args[1]["Item"]
    assert item["request_id"] == "req-1"
    assert item["session_id"] == "sess-1"
    assert item["question"] == "What is X?"
    assert item["arm_id"] == "A"
    assert item["latency_ms"] == 150
    assert "created_at" in item
    assert len(item["retrieved"]) == 1
    assert item["retrieved"][0]["doc_id"] == "d1"
    assert item["retrieved"][0]["chunk_id"] == "c1"


@patch("service.storage_ddb._get_interactions_table")
def test_create_interaction_converts_float_scores_to_decimal(mock_get_interactions_table):
    """create_interaction converts float scores in retrieved to Decimal."""
    table = MagicMock()
    mock_get_interactions_table.return_value = table

    create_interaction(
        request_id="req-2",
        session_id="s2",
        question="Q?",
        arm_id="B",
        retrieved=[{"doc_id": "d1", "chunk_id": "c1", "score": 0.75}],
        latency_ms=100,
    )

    item = table.put_item.call_args[1]["Item"]
    score = item["retrieved"][0]["score"]
    assert isinstance(score, Decimal)
    assert score == Decimal("0.75")


@patch("service.storage_ddb._get_interactions_table")
def test_get_interaction_returns_item(mock_get_interactions_table):
    """get_interaction returns the Item when present."""
    table = MagicMock()
    table.get_item.return_value = {
        "Item": {
            "request_id": "req-x",
            "session_id": "sx",
            "question": "Q?",
            "arm_id": "C",
        }
    }
    mock_get_interactions_table.return_value = table

    result = get_interaction("req-x")

    assert result is not None
    assert result["request_id"] == "req-x"
    assert result["session_id"] == "sx"


@patch("service.storage_ddb._get_interactions_table")
def test_get_interaction_returns_none_when_missing(mock_get_interactions_table):
    """get_interaction returns None when Item is absent."""
    table = MagicMock()
    table.get_item.return_value = {}
    mock_get_interactions_table.return_value = table

    result = get_interaction("nonexistent")

    assert result is None


@patch("service.storage_ddb._get_interactions_table")
def test_set_interaction_reward_updates_reward(mock_get_interactions_table):
    """set_interaction_reward calls update_item with reward 0 or 1."""
    table = MagicMock()
    mock_get_interactions_table.return_value = table

    set_interaction_reward("req-3", 1)

    table.update_item.assert_called_once()
    call_kw = table.update_item.call_args[1]
    assert call_kw["Key"]["request_id"] == "req-3"
    assert call_kw["UpdateExpression"] == "SET reward = :r"
    assert call_kw["ExpressionAttributeValues"][":r"] == 1

    table.reset_mock()
    set_interaction_reward("req-4", 0)
    assert table.update_item.call_args[1]["ExpressionAttributeValues"][":r"] == 0
