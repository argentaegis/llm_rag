"""Thompson Sampling bandit for RAG arm selection."""

import random
from typing import Literal

ARM_CONFIGS: dict[str, dict] = {
    "A": {"top_k": 4, "prompt_variant": "A"},
    "B": {"top_k": 4, "prompt_variant": "B"},
    "C": {"top_k": 8, "prompt_variant": "A"},
    "D": {"top_k": 8, "prompt_variant": "B"},
}


def select_arm(stats: dict[str, dict]) -> str:
    """Sample Beta(1+wins, 1+losses) per arm, return argmax arm_id."""
    samples: dict[str, float] = {}
    for arm_id in ARM_CONFIGS:
        s = stats.get(arm_id, {})
        wins = s.get("wins", 0)
        losses = s.get("losses", 0)
        p = random.betavariate(1 + wins, 1 + losses)
        samples[arm_id] = p
    return max(samples, key=samples.get)


def get_arm_config(arm_id: str) -> dict:
    """Return {top_k, prompt_variant} for arm."""
    if arm_id not in ARM_CONFIGS:
        raise KeyError(f"Unknown arm_id: {arm_id}")
    return ARM_CONFIGS[arm_id].copy()
