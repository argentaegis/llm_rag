"""Tests for OpenSearch client."""

from unittest.mock import MagicMock, patch

import pytest

from common.opensearch_client import (
    OPENSEARCH_NOT_CONFIGURED_MSG,
    _build_bulk_actions,
    knn_search,
    upsert_chunks,
)


@patch("common.opensearch_client.settings")
def test_upsert_chunks_raises_when_not_configured(mock_settings):
    """upsert_chunks raises RuntimeError when OPENSEARCH_ENDPOINT is empty."""
    mock_settings.opensearch_endpoint = ""
    with pytest.raises(RuntimeError, match=OPENSEARCH_NOT_CONFIGURED_MSG):
        upsert_chunks("test-index", [])


@patch("common.opensearch_client.settings")
def test_knn_search_raises_when_not_configured(mock_settings):
    """knn_search raises RuntimeError when OPENSEARCH_ENDPOINT is empty."""
    mock_settings.opensearch_endpoint = ""
    with pytest.raises(RuntimeError, match=OPENSEARCH_NOT_CONFIGURED_MSG):
        knn_search("test-index", [0.1] * 512, 5)


@patch("common.opensearch_client._get_client")
@patch("common.opensearch_client.settings")
def test_upsert_chunks_calls_bulk(mock_settings, mock_get_client):
    """upsert_chunks searches for existing docs, then bulks index."""
    mock_settings.opensearch_endpoint = "stub.us-east-1.aoss.amazonaws.com"

    mock_client = MagicMock()
    mock_client.indices.exists.return_value = True
    mock_client.search.return_value = {"hits": {"hits": []}}  # no existing docs
    mock_client.bulk.return_value = {"errors": False}
    mock_get_client.return_value = mock_client

    chunks = [
        {
            "stable_id": "c1",
            "vector": [0.1] * 512,
            "doc_id": "d1",
            "chunk_id": "d1:0",
            "text": "Hello",
            "source": "doc1.txt",
        }
    ]
    upsert_chunks("test-index", chunks)

    mock_client.search.assert_called_once()
    mock_client.bulk.assert_called_once()
    call_body = mock_client.bulk.call_args[1]["body"]
    assert call_body[0] == {"index": {"_index": "test-index"}}
    assert call_body[1]["vector"] == [0.1] * 512
    assert call_body[1]["doc_id"] == "d1"
    assert call_body[1]["text"] == "Hello"
    assert call_body[1]["stable_id"] == "c1"


@patch("common.opensearch_client._get_client")
@patch("common.opensearch_client.settings")
def test_knn_search_returns_results(mock_settings, mock_get_client):
    """knn_search returns parsed results when configured."""
    mock_settings.opensearch_endpoint = "stub.us-east-1.aoss.amazonaws.com"

    mock_client = MagicMock()
    mock_client.search.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {"doc_id": "d1", "chunk_id": "d1:0", "text": "Hello"},
                    "_score": 0.95,
                }
            ]
        }
    }
    mock_get_client.return_value = mock_client

    results = knn_search("test-index", [0.1] * 512, 5)

    assert len(results) == 1
    assert results[0]["doc_id"] == "d1"
    assert results[0]["chunk_id"] == "d1:0"
    assert results[0]["text"] == "Hello"
    assert results[0]["score"] == 0.95


def test_build_bulk_actions_structure():
    """_build_bulk_actions produces correct structure with stable_id."""
    chunks = [
        {
            "stable_id": "s1",
            "vector": [0.1] * 512,
            "doc_id": "d1",
            "chunk_id": "d1:0",
            "text": "Hello",
            "source": "doc1.txt",
        }
    ]
    actions = _build_bulk_actions("my-index", chunks)
    assert len(actions) == 2  # 1 chunk: action + doc
    assert actions[0] == {"index": {"_index": "my-index"}}
    assert actions[1]["stable_id"] == "s1"
    assert actions[1]["vector"] == [0.1] * 512
    assert actions[1]["doc_id"] == "d1"
    assert actions[1]["source"] == "doc1.txt"


@patch("common.opensearch_client._get_client")
@patch("common.opensearch_client.settings")
def test_upsert_chunks_deletes_existing_by_source_then_indexes(mock_settings, mock_get_client):
    """Re-ingest: search finds existing docs, bulk delete then bulk index."""
    mock_settings.opensearch_endpoint = "stub.us-east-1.aoss.amazonaws.com"
    mock_client = MagicMock()
    mock_client.indices.exists.return_value = True
    mock_client.search.return_value = {
        "hits": {"hits": [{"_id": "old1"}, {"_id": "old2"}]}
    }
    mock_client.bulk.return_value = {"errors": False}
    mock_get_client.return_value = mock_client

    chunks = [
        {
            "stable_id": "s1",
            "vector": [0.1] * 512,
            "doc_id": "d1",
            "chunk_id": "d1:0",
            "text": "Updated",
            "source": "doc1.txt",
        }
    ]
    upsert_chunks("test-index", chunks)

    mock_client.search.assert_called_once()
    assert mock_client.bulk.call_count == 2  # delete, then index
    delete_body = mock_client.bulk.call_args_list[0][1]["body"]
    assert delete_body[0] == {"delete": {"_index": "test-index", "_id": "old1"}}
    assert delete_body[1] == {"delete": {"_index": "test-index", "_id": "old2"}}
    index_body = mock_client.bulk.call_args_list[1][1]["body"]
    assert index_body[0] == {"index": {"_index": "test-index"}}
    assert index_body[1]["text"] == "Updated"
