"""Tests for service.prompts."""

import pytest

from service.prompts import PROMPT_VARIANTS, build_prompt


def test_build_prompt_includes_question():
    """build_prompt includes the question in the output."""
    contexts = [{"doc_id": "d1", "chunk_id": "0", "text": "Some context."}]
    result = build_prompt("A", "What is X?", contexts)
    assert "What is X?" in result
    assert "Question:" in result


def test_build_prompt_includes_contexts():
    """build_prompt includes all context chunks."""
    contexts = [
        {"doc_id": "d1", "chunk_id": "0", "text": "First chunk."},
        {"doc_id": "d2", "chunk_id": "1", "text": "Second chunk."},
    ]
    result = build_prompt("A", "Q?", contexts)
    assert "First chunk." in result
    assert "Second chunk." in result
    assert "[d1:0]" in result
    assert "[d2:1]" in result


def test_build_prompt_variant_a_different_from_b():
    """Variant A and B produce different instruction text."""
    contexts = [{"doc_id": "d1", "chunk_id": "0", "text": "Context"}]
    prompt_a = build_prompt("A", "Q?", contexts)
    prompt_b = build_prompt("B", "Q?", contexts)
    assert prompt_a != prompt_b
    assert "Context" in prompt_a and "Context" in prompt_b


def test_build_prompt_variants_have_refusal_instruction():
    """Both variants instruct to refuse when insufficient evidence."""
    for variant in PROMPT_VARIANTS:
        instruction = PROMPT_VARIANTS[variant]
        assert "Insufficient evidence" in instruction or "insufficient" in instruction.lower()


def test_build_prompt_raises_for_unknown_variant():
    """build_prompt raises KeyError for unknown variant."""
    with pytest.raises(KeyError, match="Unknown prompt_variant"):
        build_prompt("Z", "Q?", [])
