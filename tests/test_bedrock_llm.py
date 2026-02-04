"""Tests for service.bedrock_llm."""

import json
from unittest.mock import MagicMock, patch

import pytest

from service.bedrock_llm import generate


def test_generate_raises_when_not_configured():
    """generate raises RuntimeError when BEDROCK_MODEL_ID is empty."""
    with patch("service.bedrock_llm.settings") as mock_settings:
        mock_settings.bedrock_model_id = ""
        mock_settings.aws_region = "us-east-1"
        with pytest.raises(RuntimeError, match="not configured"):
            generate("test prompt")


def test_generate_calls_invoke_model_with_claude_format():
    """generate calls invoke_model with correct Claude 3 body format."""
    with patch("service.bedrock_llm.settings") as mock_settings:
        mock_settings.bedrock_model_id = "anthropic.claude-3-sonnet-v1"
        mock_settings.aws_region = "us-east-1"

        mock_resp = MagicMock()
        mock_resp["body"].read.return_value = json.dumps(
            {"content": [{"type": "text", "text": "Generated answer"}]}
        ).encode()

        with patch("boto3.client") as mock_client:
            mock_bedrock = MagicMock()
            mock_bedrock.invoke_model.return_value = mock_resp
            mock_client.return_value = mock_bedrock

            result = generate("Hello")

            assert result == "Generated answer"
            call_args = mock_bedrock.invoke_model.call_args
            body = json.loads(call_args.kwargs["body"])
            assert body["anthropic_version"] == "bedrock-2023-05-31"
            assert body["max_tokens"] == 600
            assert body["temperature"] == 0.2
            assert body["messages"][0]["role"] == "user"
            assert body["messages"][0]["content"][0]["text"] == "Hello"
            assert call_args.kwargs["modelId"] == "anthropic.claude-3-sonnet-v1"


def test_generate_returns_empty_string_when_no_content():
    """generate returns empty string when response has no content."""
    with patch("service.bedrock_llm.settings") as mock_settings:
        mock_settings.bedrock_model_id = "anthropic.claude-3-sonnet-v1"
        mock_settings.aws_region = "us-east-1"

        mock_resp = MagicMock()
        mock_resp["body"].read.return_value = json.dumps({"content": []}).encode()

        with patch("boto3.client") as mock_client:
            mock_bedrock = MagicMock()
            mock_bedrock.invoke_model.return_value = mock_resp
            mock_client.return_value = mock_bedrock

            result = generate("Hello")
            assert result == ""
