"""CLI: walk docs, extract text, chunk, embed, upsert to OpenSearch."""

import argparse
import logging
import shutil
from pathlib import Path

from ingest.bedrock_embeddings import embed_texts
from ingest.chunking import chunk_text
from ingest.text_extract import extract_text, SUPPORTED
from common.opensearch_client import upsert_chunks

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_INDEX = "rag-chunks"


def run(docs_path: str, index: str, chunk_size: int, overlap: int, ingested_path: str | None) -> None:
    """Walk docs, extract, chunk, embed, upsert. Optionally move processed files to ingested/."""
    docs_dir = Path(docs_path)
    if not docs_dir.is_dir():
        logger.error("Docs path is not a directory: %s", docs_path)
        raise SystemExit(1)
    extensions = SUPPORTED
    files = sorted(
        p for p in docs_dir.rglob("*") if p.is_file() and p.suffix.lower() in extensions
    )
    all_chunks = []
    processed_files: list[Path] = []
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
        processed_files.append(f)
    if not all_chunks:
        logger.info("No chunks to ingest")
        return
    texts = [c["text"] for c in all_chunks]
    vectors = embed_texts(texts)
    for chunk, vec in zip(all_chunks, vectors):
        chunk["vector"] = vec
    upsert_chunks(index, all_chunks)
    logger.info("Ingested %d chunks into index %s", len(all_chunks), index)
    if ingested_path and processed_files:
        ingested_dir = Path(ingested_path)
        ingested_dir.mkdir(parents=True, exist_ok=True)
        for f in processed_files:
            try:
                rel = f.relative_to(docs_dir)
            except ValueError:
                rel = Path(f.name)
            dest = ingested_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(dest))
            logger.info("Moved %s -> %s", f.name, dest)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest docs into OpenSearch")
    parser.add_argument("--docs", default="./docs", help="Path to docs folder")
    parser.add_argument("--index", default=DEFAULT_INDEX, help="OpenSearch index name")
    parser.add_argument("--chunk-size", type=int, default=800, help="Chunk size")
    parser.add_argument("--overlap", type=int, default=150, help="Overlap between chunks")
    parser.add_argument(
        "--ingested",
        default="./ingested",
        metavar="DIR",
        help="Move processed files here after ingest (default: ./ingested)",
    )
    parser.add_argument("--no-move", action="store_true", help="Do not move files to ingested/")
    args = parser.parse_args()
    run(
        docs_path=args.docs,
        index=args.index,
        chunk_size=args.chunk_size,
        overlap=args.overlap,
        ingested_path=None if args.no_move else args.ingested,
    )


if __name__ == "__main__":
    main()
