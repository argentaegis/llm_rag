"""Tests for Bedrock embeddings."""

import json
from unittest.mock import MagicMock, patch

import pytest

from ingest.bedrock_embeddings import BEDROCK_NOT_CONFIGURED_MSG, embed_texts


@patch("ingest.bedrock_embeddings.settings")
def test_embed_texts_raises_when_not_configured(mock_settings):
    """embed_texts raises RuntimeError when BEDROCK_EMBED_MODEL_ID is empty."""
    mock_settings.bedrock_embed_model_id = ""
    with pytest.raises(RuntimeError, match=BEDROCK_NOT_CONFIGURED_MSG):
        embed_texts(["hello"])


@patch("ingest.bedrock_embeddings.settings")
def test_embed_texts_empty_input_returns_empty_list(mock_settings):
    """Empty input returns empty list without calling Bedrock."""
    mock_settings.bedrock_embed_model_id = "amazon.titan-embed-text-v2:0"
    mock_settings.aws_region = "us-east-1"
    assert embed_texts([]) == []


@patch("ingest.bedrock_embeddings.boto3")
def test_embed_texts_returns_vectors(mock_boto3):
    """embed_texts returns 512-dim vectors from mocked Bedrock."""
    vec = [0.1] * 512
    mock_client = MagicMock()
    mock_client.invoke_model.return_value = {
        "body": MagicMock(read=lambda: json.dumps({"embedding": vec}).encode()),
    }
    mock_boto3.client.return_value = mock_client

    with patch("ingest.bedrock_embeddings.settings") as mock_settings:
        mock_settings.bedrock_embed_model_id = "amazon.titan-embed-text-v2:0"
        mock_settings.aws_region = "us-east-1"
        result = embed_texts(["hello"])
        assert len(result) == 1
        assert len(result[0]) == 512

    mock_client.invoke_model.assert_called_once()
    call_body = mock_client.invoke_model.call_args[1]["body"]
    body = json.loads(call_body)
    assert body["inputText"] == "hello"
    assert body["dimensions"] == 512
