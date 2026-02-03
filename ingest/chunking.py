"""Deterministic text chunking with stable IDs for RAG citations."""

import hashlib


def chunk_text(
    text: str,
    doc_id: str,
    source: str,
    chunk_size: int = 800,
    overlap: int = 150,
) -> list[dict]:
    """Split text into overlapping chunks with stable IDs.

    Returns list of {id, doc_id, chunk_id, text, source}.
    - chunk_id: {doc_id}:{chunk_index}
    - id: SHA256 hex of (doc_id, chunk_index, text) for dedup on reingest.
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
        chunk_id_hash = hashlib.sha256(
            f"{doc_id}:{i}:{chunk_text_str}".encode()
        ).hexdigest()
        chunks.append(
            {
                "id": chunk_id_hash,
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
