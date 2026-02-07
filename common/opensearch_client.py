"""OpenSearch Serverless vector client for RAG (Titan V2, 512 dims)."""

import logging
import re

import boto3
from opensearchpy import AWSV4SignerAuth, OpenSearch, RequestsHttpConnection
from opensearchpy.exceptions import NotFoundError

from common.config import settings

logger = logging.getLogger(__name__)
OPENSEARCH_NOT_CONFIGURED_MSG = "OpenSearch not configured: OPENSEARCH_ENDPOINT is empty"


def _get_client():
    """Build OpenSearch client with SigV4 auth for OpenSearch Serverless."""
    if not settings.opensearch_endpoint:
        raise RuntimeError(OPENSEARCH_NOT_CONFIGURED_MSG)
    host = re.sub(r"^https?://", "", settings.opensearch_endpoint.strip())
    creds = boto3.Session().get_credentials()
    auth = AWSV4SignerAuth(creds, settings.aws_region, service="aoss")
    return OpenSearch(
        hosts=[{"host": host, "port": 443}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        timeout=120,
    )


def _ensure_index(client: OpenSearch, index: str) -> None:
    """Create index if it doesn't exist (vector schema, dim from settings)."""
    if not client.indices.exists(index=index):
        dim = settings.opensearch_vector_dimension
        client.indices.create(
            index=index,
            body={
                "settings": {"index": {"knn": True}},
                "mappings": {
                    "properties": {
                        "vector": {
                            "type": "knn_vector",
                            "dimension": dim,
                        },
                        "doc_id": {"type": "keyword"},
                        "chunk_id": {"type": "keyword"},
                        "text": {"type": "text"},
                        "source": {"type": "keyword"},
                        "stable_id": {"type": "keyword"},
                    }
                },
            },
        )


def _delete_docs_by_source(client, index: str, source: str) -> int:
    """Delete documents matching source. Returns count deleted.
    Uses search + bulk delete (AOSS supports these; delete_by_query is not supported).
    Catches NotFoundError: AOSS can return index_not_found for search right after create (eventual consistency)."""
    if not client.indices.exists(index=index):
        return 0
    try:
        resp = client.search(
            index=index,
            body={
                "query": {"term": {"source": source}},
                "size": 10000,
                "_source": False,
            },
        )
    except NotFoundError:
        return 0  # Index not ready yet or gone; nothing to delete
    hits = resp.get("hits", {}).get("hits", [])
    if not hits:
        return 0
    ids = [h["_id"] for h in hits]
    delete_actions = [{"delete": {"_index": index, "_id": doc_id}} for doc_id in ids]
    client.bulk(body=delete_actions)
    return len(ids)


def _build_bulk_actions(index: str, chunks: list[dict]) -> list:
    """Build bulk index actions (list of action+doc pairs) for given chunks.
    AOSS does not support _id in bulk index; we achieve idempotency via
    search + bulk-delete by _id before indexing."""
    actions = []
    for chunk in chunks:
        actions.append({"index": {"_index": index}})
        actions.append(
            {
                "vector": chunk["vector"],
                "doc_id": chunk["doc_id"],
                "chunk_id": chunk["chunk_id"],
                "text": chunk["text"],
                "source": chunk.get("source", ""),
                "stable_id": chunk.get("stable_id", chunk.get("id", "")),
            }
        )
    return actions


def upsert_chunks(index: str, chunks: list[dict]) -> None:
    """Upsert chunks to OpenSearch (idempotent per source).
    Each chunk dict: stable_id, vector, doc_id, chunk_id, text, source.
    Deletes existing docs by source before indexing (search + bulk delete).
    AOSS does not support _id in bulk index or delete_by_query. Raises RuntimeError if OPENSEARCH_ENDPOINT is empty."""
    if not settings.opensearch_endpoint:
        raise RuntimeError(OPENSEARCH_NOT_CONFIGURED_MSG)
    client = _get_client()
    _ensure_index(client, index)
    unique_sources = {chunk.get("source", "") for chunk in chunks}
    deleted_total = 0
    for source in unique_sources:
        n = _delete_docs_by_source(client, index, source)
        deleted_total += n
    if deleted_total:
        logger.info("Deleted %d existing doc(s) for %d source(s)", deleted_total, len(unique_sources))
    actions = _build_bulk_actions(index, chunks)
    if actions:
        resp = client.bulk(body=actions)
        logger.info("Indexed %d chunk(s)", len(chunks))
        if resp.get("errors"):
            failed = [i for i in resp.get("items", []) if "index" in i and i["index"].get("error")]
            err_msg = "; ".join(
                str(i["index"]["error"].get("reason", i["index"]["error"]))
                for i in failed[:5]
            )
            if len(failed) > 5:
                err_msg += f" ... and {len(failed) - 5} more"
            raise RuntimeError(f"OpenSearch bulk errors: {err_msg}")


def knn_search(index: str, query_vector: list[float], top_k: int) -> list[dict]:
    """KNN search by embedding. Returns list of {doc_id, chunk_id, text, score}.
    Raises RuntimeError if OPENSEARCH_ENDPOINT is empty."""
    if not settings.opensearch_endpoint:
        raise RuntimeError(OPENSEARCH_NOT_CONFIGURED_MSG)
    client = _get_client()
    resp = client.search(
        index=index,
        body={
            "size": top_k,
            "query": {
                "knn": {"vector": {"vector": query_vector, "k": top_k}}
            },
            "_source": ["doc_id", "chunk_id", "text"],
        },
    )
    hits = resp.get("hits", {}).get("hits", [])
    return [
        {
            "doc_id": h["_source"]["doc_id"],
            "chunk_id": h["_source"]["chunk_id"],
            "text": h["_source"]["text"],
            "score": float(h.get("_score", 0)),
        }
        for h in hits
    ]
