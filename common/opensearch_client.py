"""OpenSearch Serverless vector client for RAG (Titan V2, 512 dims)."""

import re

import boto3
from opensearchpy import AWSV4SignerAuth, OpenSearch, RequestsHttpConnection

from common.config import settings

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
                    }
                },
            },
        )


def upsert_chunks(index: str, chunks: list[dict]) -> None:
    """Upsert chunks to OpenSearch index.
    Each chunk dict: id, vector, doc_id, chunk_id, text, source.
    Raises RuntimeError if OPENSEARCH_ENDPOINT is empty."""
    if not settings.opensearch_endpoint:
        raise RuntimeError(OPENSEARCH_NOT_CONFIGURED_MSG)
    client = _get_client()
    _ensure_index(client, index)
    actions = []
    for chunk in chunks:
        # OpenSearch Serverless vector collections do not support _id in bulk index
        actions.append({"index": {"_index": index}})
        actions.append(
            {
                "vector": chunk["vector"],
                "doc_id": chunk["doc_id"],
                "chunk_id": chunk["chunk_id"],
                "text": chunk["text"],
                "source": chunk.get("source", ""),
            }
        )
    if actions:
        # OpenSearch Serverless does not support refresh=true on bulk
        resp = client.bulk(body=actions)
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
