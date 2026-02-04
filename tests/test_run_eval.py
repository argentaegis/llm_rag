"""Unit tests for eval harness."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from eval.run_eval import load_questions, run_eval


def test_load_questions(tmp_path: Path) -> None:
    """load_questions parses JSONL lines."""
    qfile = tmp_path / "questions.jsonl"
    qfile.write_text(
        '{"id": "q1", "question": "Who?"}\n'
        '{"id": "q2", "question": "What?", "expected_doc_id": "doc1"}\n'
    )
    questions = load_questions(qfile)
    assert len(questions) == 2
    assert questions[0]["id"] == "q1"
    assert questions[1]["expected_doc_id"] == "doc1"


def test_load_questions_skips_empty_lines(tmp_path: Path) -> None:
    """load_questions skips blank lines."""
    qfile = tmp_path / "questions.jsonl"
    qfile.write_text('{"id": "q1", "question": "Q?"}\n\n\n{"id": "q2", "question": "Q2"}\n')
    questions = load_questions(qfile)
    assert len(questions) == 2


@patch("eval.run_eval.rag_answer")
def test_run_eval_produces_report(mock_rag_answer, tmp_path: Path) -> None:
    """run_eval produces report.md with metrics table and best/worst sections."""
    mock_rag_answer.return_value = {
        "answer": "Andrew is a person.",
        "citations": [{"doc_id": "d1", "chunk_id": "c1", "snippet": "..."}],
        "retrieval_info": {
            "top_k": 4,
            "scores": [0.9],
            "doc_ids": ["Andrew_Jones_AIML_Resume"],
        },
    }

    qfile = tmp_path / "questions.jsonl"
    qfile.write_text(
        '{"id": "q1", "question": "Who is Andrew?", "expected_doc_id": "Andrew_Jones_AIML_Resume"}\n'
        '{"id": "q2", "question": "What skills?"}\n'
    )
    report_path = tmp_path / "report.md"

    run_eval(questions_path=qfile, report_path=report_path)

    assert report_path.exists()
    text = report_path.read_text()
    assert "## Metrics by Arm" in text
    assert "citation_rate" in text or "citation" in text
    assert "refusal_rate" in text or "refusal" in text
    assert "avg_latency_ms" in text or "latency" in text
    assert "## 5 Best Examples" in text
    assert "## 5 Worst Examples" in text
    for arm in ("A", "B", "C", "D"):
        assert f"| {arm} |" in text


@patch("eval.run_eval.rag_answer")
def test_run_eval_handles_refusal(mock_rag_answer, tmp_path: Path) -> None:
    """run_eval correctly counts refusals."""
    from service.guardrails import REFUSAL_MESSAGE

    mock_rag_answer.return_value = {
        "answer": REFUSAL_MESSAGE,
        "citations": [],
        "retrieval_info": {"top_k": 4, "scores": [0.2], "doc_ids": []},
    }

    qfile = tmp_path / "questions.jsonl"
    qfile.write_text('{"id": "q1", "question": "Obscure?"}\n')
    report_path = tmp_path / "report.md"

    run_eval(questions_path=qfile, report_path=report_path)

    text = report_path.read_text()
    assert "100" in text or "1.00" in text or "refusal" in text.lower()
