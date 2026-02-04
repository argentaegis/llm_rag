"""FastAPI application for RAG service."""

import logging
import time
import uuid

from fastapi import FastAPI, HTTPException

from common.config import settings
from service.bandit import get_arm_config, select_arm
from service.logging import log_chat, log_feedback
from service.rag import rag_answer
from service.schemas import ChatRequest, ChatResponse, FeedbackRequest, FeedbackResponse
from service.storage_ddb import create_interaction, get_arm_stats, get_interaction, set_interaction_reward, update_arm

logging.basicConfig(level=getattr(logging, settings.log_level.upper()))

app = FastAPI(
    title="RAG Service",
    description="AWS Bedrock RAG with citations and Thompson Sampling bandit",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Health check for load balancers and readiness probes."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Readiness check: config and backends required for /chat.
    Returns 200 if chat-capable, 503 if misconfigured."""
    import boto3

    from common.config import settings

    checks: dict[str, bool | str] = {}
    ok = True

    checks["bedrock_model_id"] = bool(settings.bedrock_model_id and settings.bedrock_model_id != "stub")
    checks["bedrock_embed_model_id"] = bool(settings.bedrock_embed_model_id and settings.bedrock_embed_model_id != "stub")
    checks["opensearch_endpoint"] = bool(settings.opensearch_endpoint and settings.opensearch_endpoint.strip())
    checks["ddb_stats_table"] = bool(settings.ddb_stats_table)
    checks["ddb_interactions_table"] = bool(settings.ddb_interactions_table)

    try:
        creds = boto3.Session().get_credentials()
        checks["aws_credentials"] = creds is not None and creds.access_key is not None
    except Exception as e:
        checks["aws_credentials"] = str(e)
        ok = False

    if not all(v is True for v in checks.values() if isinstance(v, bool)):
        ok = False

    status = 200 if ok else 503
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=status,
        content={"ready": ok, "checks": checks},
    )


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    """Chat with RAG: select arm, retrieve, generate, log interaction."""
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    stats = get_arm_stats()
    arm_id = select_arm(stats)
    arm_config = get_arm_config(arm_id)

    result = rag_answer(
        req.question,
        arm_config,
        max_tokens=req.max_tokens,
        temperature=req.temperature,
    )

    latency_ms = int((time.perf_counter() - start) * 1000)
    citations = result["citations"]
    retrieval_info = result["retrieval_info"]
    scores = retrieval_info.get("scores") or []
    retrieved = [
        {"doc_id": c["doc_id"], "chunk_id": c["chunk_id"], "score": s}
        for c, s in zip(citations, scores)
    ]

    create_interaction(
        request_id=request_id,
        session_id=req.session_id,
        question=req.question,
        arm_id=arm_id,
        retrieved=retrieved,
        latency_ms=latency_ms,
    )

    log_chat(request_id=request_id, arm_id=arm_id, latency_ms=latency_ms)

    return ChatResponse(
        request_id=request_id,
        answer=result["answer"],
        citations=citations,
        arm_id=arm_id,
        retrieval=retrieval_info,
        latency_ms=latency_ms,
    )


@app.post("/feedback", response_model=FeedbackResponse)
def feedback(req: FeedbackRequest) -> FeedbackResponse:
    """Submit feedback (reward 0 or 1) for a chat request."""
    item = get_interaction(req.request_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Interaction not found")
    arm_id = item["arm_id"]

    set_interaction_reward(req.request_id, req.reward)
    update_arm(arm_id, req.reward)
    log_feedback(request_id=req.request_id, arm_id=arm_id, reward=req.reward)

    return FeedbackResponse(ok=True)
