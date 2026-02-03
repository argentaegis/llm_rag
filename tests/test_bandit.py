"""Tests for Thompson Sampling bandit."""

import random

import pytest

from service.bandit import ARM_CONFIGS, get_arm_config, select_arm


def test_select_arm_returns_valid_arm():
    """select_arm returns one of A, B, C, D."""
    stats = {"A": {"wins": 1, "losses": 0}, "B": {"wins": 0, "losses": 1}}
    arm = select_arm(stats)
    assert arm in ("A", "B", "C", "D")


def test_select_arm_handles_missing_stats():
    """Missing arms are treated as wins=0, losses=0."""
    random.seed(42)
    arm = select_arm({})
    assert arm in ("A", "B", "C", "D")
    arm2 = select_arm({"A": {"wins": 0, "losses": 0}})
    assert arm2 in ("A", "B", "C", "D")


def test_get_arm_config_returns_config():
    """get_arm_config returns correct top_k and prompt_variant."""
    config = get_arm_config("A")
    assert config == {"top_k": 4, "prompt_variant": "A"}
    config = get_arm_config("C")
    assert config == {"top_k": 8, "prompt_variant": "A"}


def test_get_arm_config_raises_for_unknown():
    """get_arm_config raises KeyError for unknown arm."""
    with pytest.raises(KeyError, match="Unknown arm_id"):
        get_arm_config("X")


def test_select_arm_prefers_winning_arm():
    """With many wins on A, A is chosen more often."""
    random.seed(123)
    stats = {
        "A": {"wins": 50, "losses": 5},
        "B": {"wins": 2, "losses": 10},
        "C": {"wins": 2, "losses": 10},
        "D": {"wins": 2, "losses": 10},
    }
    chosen = [select_arm(stats) for _ in range(100)]
    a_count = chosen.count("A")
    assert a_count >= 50
