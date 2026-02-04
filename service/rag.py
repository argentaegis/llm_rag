"""RAG core: retrieval, prompting, answer generation with citations."""

from common.opensearch_client import knn_search
from ingest.bedrock_embeddings import embed_texts

from service.bedrock_llm import generate
from service.guardrails import REFUSAL_MESSAGE, should_refuse, truncate_answer, truncate_question
from service.prompts import build_prompt

SNIPPET_MAX_LEN = 200


def retrieve(question: str, top_k: int, index: str = "rag-chunks") -> list[dict]:
    """Embed question, run KNN search, return retrieved chunks with scores.

    Args:
        question: User question.
        top_k: Number of chunks to retrieve.
        index: OpenSearch index name.

    Returns:
        List of {doc_id, chunk_id, text, score}.
    """
    if not question.strip():
        return []
    vectors = embed_texts([question])
    if not vectors:
        return []
    query_vec = vectors[0]
    return knn_search(index, query_vec, top_k)


def rag_answer(
    question: str,
    arm_config: dict,
    index: str = "rag-chunks",
    max_tokens: int = 600,
    temperature: float = 0.2,
) -> dict:
    """Generate RAG answer with citations, or refuse if insufficient evidence.

    Refuses when:
    - No chunks are retrieved, or
    - max(retrieval scores) < similarity_threshold (from config).

    Args:
        question: User question.
        arm_config: {top_k, prompt_variant} from bandit.
        index: OpenSearch index name.
        max_tokens: Max tokens for generation.
        temperature: Sampling temperature.

    Returns:
        {answer, citations, retrieval_info: {top_k, scores}}.
        Citations are built from retrieved chunks (snippet truncated to 200 chars).
    """
    top_k = arm_config.get("top_k", 4)
    prompt_variant = arm_config.get("prompt_variant", "A")

    question = truncate_question(question)
    chunks = retrieve(question, top_k=top_k, index=index)
    scores = [c.get("score", 0) for c in chunks]

    doc_ids = list({c["doc_id"] for c in chunks}) if chunks else []

    if should_refuse(chunks):
        return {
            "answer": REFUSAL_MESSAGE,
            "citations": [],
            "retrieval_info": {
                "top_k": top_k,
                "scores": scores if scores else None,
                "doc_ids": doc_ids,
            },
        }

    contexts = [
        {"doc_id": c["doc_id"], "chunk_id": c["chunk_id"], "text": c["text"]}
        for c in chunks
    ]
    prompt = build_prompt(prompt_variant, question, contexts)
    answer = generate(prompt, max_tokens=max_tokens, temperature=temperature)
    answer = truncate_answer(answer)

    # Build citations: truncate text to SNIPPET_MAX_LEN for snippet
    citations = [
        {
            "doc_id": c["doc_id"],
            "chunk_id": c["chunk_id"],
            "snippet": (c["text"] or "")[:SNIPPET_MAX_LEN],
        }
        for c in chunks
    ]

    return {
        "answer": answer,
        "citations": citations,
        "retrieval_info": {"top_k": top_k, "scores": scores, "doc_ids": doc_ids},
    }
