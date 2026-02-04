"""Offline evaluation harness: run fixed questions against all arms, produce report."""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure .env is loaded (config uses pydantic-settings which loads .env)
from dotenv import load_dotenv

load_dotenv()

from service.bandit import ARM_CONFIGS, get_arm_config
from service.guardrails import REFUSAL_MESSAGE
from service.rag import rag_answer


def load_questions(path: Path) -> list[dict]:
    """Load questions from JSONL file. Each line: {id, question, expected_doc_id?}."""
    questions = []
    for line in path.read_text().strip().splitlines():
        if not line.strip():
            continue
        questions.append(json.loads(line))
    return questions


def run_eval(
    questions_path: Path,
    report_path: Path,
    index: str = "rag-chunks",
) -> None:
    """Run evaluation: each question × each arm, aggregate metrics, write report."""
    questions = load_questions(questions_path)
    if not questions:
        print("No questions found.", file=sys.stderr)
        sys.exit(1)

    total_calls = len(questions) * len(ARM_CONFIGS)
    print(f"Running eval: {len(questions)} questions × {len(ARM_CONFIGS)} arms = {total_calls} Bedrock/OpenSearch calls (may take several minutes).", flush=True)

    # Results: list of {q_id, question, expected_doc_id?, arm_id, answer, citations, doc_ids, latency_ms, refused}
    results: list[dict] = []
    n_questions = len(questions)
    arms = list(ARM_CONFIGS)

    for i, q in enumerate(questions, 1):
        q_id = q.get("id", "")
        question = q.get("question", "")
        expected_doc_id = q.get("expected_doc_id")

        for arm_id in arms:
            print(f"Question {i}/{n_questions} arm {arm_id} ...", flush=True)
            arm_config = get_arm_config(arm_id)
            start = time.perf_counter()
            result = rag_answer(question, arm_config, index=index, temperature=0.2)
            latency_ms = int((time.perf_counter() - start) * 1000)

            doc_ids = result.get("retrieval_info", {}).get("doc_ids") or []
            refused = result["answer"].strip() == REFUSAL_MESSAGE.strip()
            has_citation = len(result.get("citations", [])) >= 1
            retrieval_hit = (
                expected_doc_id in doc_ids
                if expected_doc_id is not None
                else None
            )

            results.append({
                "q_id": q_id,
                "question": question,
                "expected_doc_id": expected_doc_id,
                "arm_id": arm_id,
                "answer": result["answer"][:200] + "..." if len(result["answer"]) > 200 else result["answer"],
                "latency_ms": latency_ms,
                "refused": refused,
                "has_citation": has_citation,
                "retrieval_hit": retrieval_hit,
            })

    # Aggregate per arm
    n = len(questions)

    metrics: dict[str, dict] = {}
    for arm_id in arms:
        arm_results = [r for r in results if r["arm_id"] == arm_id]
        n_citation = sum(1 for r in arm_results if r["has_citation"])
        n_refused = sum(1 for r in arm_results if r["refused"])
        hits = [r["retrieval_hit"] for r in arm_results if r["retrieval_hit"] is not None]
        n_hits = sum(1 for h in hits if h)
        n_with_expected = len(hits)
        total_latency = sum(r["latency_ms"] for r in arm_results)

        citation_rate = n_citation / n if n else 0
        refusal_rate = n_refused / n if n else 0
        retrieval_hit_rate = n_hits / n_with_expected if n_with_expected else 0
        avg_latency_ms = total_latency / n if n else 0

        metrics[arm_id] = {
            "citation_rate": citation_rate,
            "retrieval_hit_rate": retrieval_hit_rate,
            "refusal_rate": refusal_rate,
            "avg_latency_ms": round(avg_latency_ms, 1),
            "n_questions": n,
        }

    # Best/worst: by latency (lower is better) among non-refused; if all refused, by retrieval_hit
    def rank_key(r: dict) -> tuple:
        if r["refused"]:
            return (1, 0, r["latency_ms"])  # refused worse
        hit = 1 if r["retrieval_hit"] else 0
        return (0, -hit, r["latency_ms"])  # prefer hit, then lower latency

    sorted_results = sorted(results, key=rank_key)
    best = sorted_results[:5]
    worst = sorted_results[-5:][::-1]

    # Write report
    now = datetime.now(timezone.utc).isoformat()
    lines = [
        "# RAG Evaluation Report",
        "",
        f"**Generated:** {now}",
        f"**Questions:** {n}",
        "",
        "## Metrics by Arm",
        "",
        "| arm_id | citation_rate | retrieval_hit_rate | refusal_rate | avg_latency_ms | n_questions |",
        "|--------|---------------|--------------------|--------------|----------------|-------------|",
    ]

    for arm_id in arms:
        m = metrics[arm_id]
        lines.append(
            f"| {arm_id} | {m['citation_rate']:.2%} | {m['retrieval_hit_rate']:.2%} | "
            f"{m['refusal_rate']:.2%} | {m['avg_latency_ms']:.1f} | {m['n_questions']} |"
        )

    lines.extend([
        "",
        "## 5 Best Examples",
        "",
    ])
    for i, r in enumerate(best, 1):
        hit_str = "✓" if r["retrieval_hit"] else ("—" if r["retrieval_hit"] is None else "✗")
        refused_str = " (refused)" if r["refused"] else ""
        lines.append(f"{i}. **{r['q_id']}** arm={r['arm_id']} hit={hit_str} latency={r['latency_ms']}ms{refused_str}")
        lines.append(f"   Q: {r['question'][:80]}...")
        lines.append("")

    lines.extend([
        "## 5 Worst Examples",
        "",
    ])
    for i, r in enumerate(worst, 1):
        hit_str = "✓" if r["retrieval_hit"] else ("—" if r["retrieval_hit"] is None else "✗")
        refused_str = " (refused)" if r["refused"] else ""
        lines.append(f"{i}. **{r['q_id']}** arm={r['arm_id']} hit={hit_str} latency={r['latency_ms']}ms{refused_str}")
        lines.append(f"   Q: {r['question'][:80]}...")
        lines.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report written to {report_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RAG evaluation harness")
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path(__file__).parent / "questions.jsonl",
        help="Path to questions JSONL file",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="Output report path (default: eval/reports/YYYYMMDDHHMMSS_report.md)",
    )
    parser.add_argument(
        "--index",
        type=str,
        default="rag-chunks",
        help="OpenSearch index name",
    )
    args = parser.parse_args()

    if not args.questions.exists():
        print(f"Questions file not found: {args.questions}", file=sys.stderr)
        sys.exit(1)

    report_path = args.report
    if report_path is None:
        reports_dir = Path(__file__).parent / "reports"
        report_path = reports_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_report.md"

    run_eval(
        questions_path=args.questions,
        report_path=report_path,
        index=args.index,
    )


if __name__ == "__main__":
    main()
