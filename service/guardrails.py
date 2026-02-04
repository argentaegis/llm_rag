"""Guardrails: refusal threshold, input length limits, output truncation.

Extensible design: add new guardrail functions and invoke them from the RAG pipeline.
"""

from common.config import settings

REFUSAL_MESSAGE = "Insufficient evidence in the documents."


def should_refuse(chunks: list[dict], threshold: float | None = None) -> bool:
    """Return True if we should refuse (empty contexts or max score below threshold).

    Score exactly at threshold is accepted (not refused).

    Args:
        chunks: Retrieved chunks with 'score' key.
        threshold: Similarity threshold; defaults to settings.similarity_threshold.

    Returns:
        True if empty or max(score) < threshold.
    """
    if threshold is None:
        threshold = settings.similarity_threshold
    if not chunks:
        return True
    scores = [c.get("score", 0) for c in chunks]
    max_score = max(scores) if scores else 0.0
    return max_score < threshold


def truncate_question(question: str, max_chars: int | None = None) -> str:
    """Truncate question to max_chars. Returns trimmed string.

    Args:
        question: User question.
        max_chars: Max length; defaults to settings.max_question_chars.

    Returns:
        Question truncated to max_chars if needed.
    """
    if max_chars is None:
        max_chars = settings.max_question_chars
    if len(question) <= max_chars:
        return question
    return question[:max_chars].rstrip()


def truncate_answer(answer: str, max_chars: int | None = None) -> str:
    """Truncate answer to max_chars. Returns trimmed string.

    Args:
        answer: LLM-generated answer.
        max_chars: Max length; defaults to settings.max_answer_chars.

    Returns:
        Answer truncated to max_chars if needed.
    """
    if max_chars is None:
        max_chars = settings.max_answer_chars
    if len(answer) <= max_chars:
        return answer
    return answer[:max_chars].rstrip()
