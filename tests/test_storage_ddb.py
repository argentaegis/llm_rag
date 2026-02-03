"""Tests for DynamoDB storage (bandit stats)."""

from unittest.mock import MagicMock, patch

import pytest

from service.storage_ddb import get_arm_stats, update_arm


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
