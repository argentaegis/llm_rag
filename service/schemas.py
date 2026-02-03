"""Pydantic models for API request/response types."""

from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request body for POST /chat."""

    session_id: str
    question: str
    max_tokens: int = 512
    temperature: float = 0.3


class Citation(BaseModel):
    """A citation referencing a document chunk."""

    doc_id: str
    chunk_id: str
    snippet: str = Field(..., max_length=200)


class RetrievalInfo(BaseModel):
    """Metadata about retrieval for a response."""

    top_k: int
    scores: list[float] | None = None


class ChatResponse(BaseModel):
    """Response body for POST /chat."""

    request_id: str
    answer: str
    citations: list[Citation]
    arm_id: str
    retrieval: RetrievalInfo
    latency_ms: int


class FeedbackRequest(BaseModel):
    """Request body for POST /feedback."""

    request_id: str
    reward: Literal[0, 1]


class FeedbackResponse(BaseModel):
    """Response body for POST /feedback."""

    ok: bool
