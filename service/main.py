"""FastAPI application for RAG service."""

import logging

from fastapi import FastAPI

from service.config import settings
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
