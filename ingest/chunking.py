"""Deterministic text chunking with stable IDs for RAG citations."""

import hashlib


def _normalize_for_hash(text: str) -> str:
    """Deterministic normalization for stable_id hashing.
    - Windows CRLF -> LF
    - Strip trailing whitespace per line
    - Collapse 3+ newlines to 2
    - Strip leading/trailing whitespace overall
    """
    if not text:
        return ""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines = [line.rstrip() for line in lines]
    collapsed = []
    prev_empty = False
    for line in lines:
        is_empty = line == ""
        if is_empty and prev_empty:
            continue
        if is_empty:
            collapsed.append("")
            prev_empty = True
        else:
            collapsed.append(line)
            prev_empty = False
    result = "\n".join(collapsed).strip()
    while "\n\n\n" in result:
        result = result.replace("\n\n\n", "\n\n")
    return result


def chunk_text(
    text: str,
    doc_id: str,
    source: str,
    chunk_size: int = 800,
    overlap: int = 150,
) -> list[dict]:
    """Split text into overlapping chunks with stable IDs.

    Returns list of {stable_id, doc_id, chunk_id, text, source}.
    - chunk_id: {doc_id}:{chunk_index}
    - stable_id: 32-char hex from sha256(source||normalized_text).
    """
    if not text:
        return []
    if chunk_size <= 0:
        return []
    overlap = min(overlap, chunk_size - 1)
    step = chunk_size - overlap
    chunks = []
    i = 0
    start = 0
    while start < len(text):
        chunk_text_str = text[start : start + chunk_size]
        chunk_id = f"{doc_id}:{i}"
        normalized = _normalize_for_hash(chunk_text_str)
        stable_id = hashlib.sha256(
            f"{source}||{normalized}".encode("utf-8")
        ).hexdigest()[:32]
        chunks.append(
            {
                "stable_id": stable_id,
                "doc_id": doc_id,
                "chunk_id": chunk_id,
                "text": chunk_text_str,
                "source": source,
            }
        )
        i += 1
        start += step
        if step <= 0:
            break
    return chunks
