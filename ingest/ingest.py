"""CLI: walk docs, extract text, chunk, embed, upsert to OpenSearch."""

import argparse
import logging
from pathlib import Path

from ingest.bedrock_embeddings import embed_texts
from ingest.chunking import chunk_text
from ingest.text_extract import extract_text, SUPPORTED
from service.opensearch_client import upsert_chunks

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_INDEX = "rag-chunks"


def run(docs_path: str, index: str, chunk_size: int, overlap: int) -> None:
    """Walk docs, extract, chunk, embed, upsert."""
    docs_dir = Path(docs_path)
    if not docs_dir.is_dir():
        logger.error("Docs path is not a directory: %s", docs_path)
        raise SystemExit(1)
    extensions = SUPPORTED
    files = sorted(
        p for p in docs_dir.rglob("*") if p.is_file() and p.suffix.lower() in extensions
    )
    all_chunks = []
    for f in files:
        try:
            text = extract_text(f)
        except Exception as e:
            logger.warning("Skip %s: %s", f, e)
            continue
        doc_id = f.stem
        try:
            source = str(f.relative_to(docs_dir))
        except ValueError:
            source = f.name
        chunks = chunk_text(text, doc_id, source, chunk_size=chunk_size, overlap=overlap)
        all_chunks.extend(chunks)
    if not all_chunks:
        logger.info("No chunks to ingest")
        return
    texts = [c["text"] for c in all_chunks]
    vectors = embed_texts(texts)
    for chunk, vec in zip(all_chunks, vectors):
        chunk["vector"] = vec
    upsert_chunks(index, all_chunks)
    logger.info("Ingested %d chunks into index %s", len(all_chunks), index)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest docs into OpenSearch")
    parser.add_argument("--docs", default="./docs", help="Path to docs folder")
    parser.add_argument("--index", default=DEFAULT_INDEX, help="OpenSearch index name")
    parser.add_argument("--chunk-size", type=int, default=800, help="Chunk size")
    parser.add_argument("--overlap", type=int, default=150, help="Overlap between chunks")
    args = parser.parse_args()
    run(
        docs_path=args.docs,
        index=args.index,
        chunk_size=args.chunk_size,
        overlap=args.overlap,
    )


if __name__ == "__main__":
    main()
