"""Environment configuration for RAG service and ingest."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    aws_region: str = "us-east-1"
    bedrock_model_id: str
    bedrock_embed_model_id: str
    opensearch_endpoint: str = ""
    opensearch_vector_dimension: int = 512  # Titan Text Embeddings V2
    ddb_stats_table: str
    ddb_interactions_table: str
    log_level: str = "INFO"
    similarity_threshold: float = 0.4
    max_question_chars: int = 2000
    max_answer_chars: int = 10000

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
