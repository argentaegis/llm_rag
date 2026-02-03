"""FastAPI application for RAG service."""

from fastapi import FastAPI

app = FastAPI(
    title="RAG Service",
    description="AWS Bedrock RAG with citations and Thompson Sampling bandit",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Health check for load balancers and readiness probes."""
    return {"status": "ok"}
