"""Runtime settings loaded from the environment and an optional root .env file."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.llm import DEFAULT_OPENROUTER_MODEL

def repo_root() -> Path:
    """Repository root. This file lives at backend/app/config.py."""
    return Path(__file__).resolve().parents[2]


def _absolute(value: str) -> str:
    path = Path(value)
    if not path.is_absolute():
        path = repo_root() / path
    return str(path)


class Settings(BaseSettings):
    """Configuration for the API process.

    Paths are resolved against the repository root so the server behaves the
    same whether it is started from the root or from backend/.
    """

    model_config = SettingsConfigDict(
        env_file=str(repo_root() / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str = ""
    openrouter_model: str = DEFAULT_OPENROUTER_MODEL
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    anthropic_api_key: str = ""
    # Empty until the operator sets a current Claude model id. This repo does
    # not guess which Anthropic id is being served.
    anthropic_model: str = ""
    anthropic_base_url: str = "https://api.anthropic.com"
    llm_mode: str = "auto"
    llm_fallback: str = "none"
    llm_timeout_seconds: float = Field(default=35.0, gt=0, le=120)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_retry_backoff_seconds: float = Field(default=0.25, ge=0, le=10)
    # USD per 1M tokens. Leave unset to record tokens without inventing a price.
    llm_input_usd_per_million: float | None = None
    llm_output_usd_per_million: float | None = None
    log_format: str = "json"

    embeddings_provider: str = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    chroma_path: str = "./data/chroma"
    # Tuned for BAAI/bge-small-en-v1.5 cosine similarity. On-topic handbook
    # chunks land around 0.70-0.85; unrelated questions land around 0.40-0.58.
    relevance_threshold: float = 0.70
    top_k: int = Field(default=4, ge=1, le=20)
    chunk_size: int = Field(default=800, ge=200, le=4000)
    chunk_overlap: int = Field(default=120, ge=0, le=1000)
    # dense keeps the original cosine cutoff. hybrid fuses BM25 with dense
    # (reciprocal rank fusion) and reranks the head of that list.
    retrieval_mode: str = "hybrid"
    candidate_k: int = Field(default=20, ge=1, le=100)
    rerank_k: int = Field(default=8, ge=1, le=50)
    rrf_k: int = Field(default=60, ge=1, le=200)
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    # Prior for the BM25 rescue gate: a below-threshold chunk is kept only when
    # it contains a query term in at most this fraction of chunks (at least one).
    bm25_rescue_df_fraction: float = Field(default=0.10, ge=0.0, le=1.0)
    # none keeps reciprocal-rank-fusion order. lexical is the offline proximity
    # reranker. colbert downloads answerai-colbert-small. The recorded BGE run
    # found lexical worse than fusion alone, so none is the default.
    reranker: str = "none"
    colbert_model: str = "answerdotai/answerai-colbert-small-v1"

    mcp_transport: str = "stdio"
    mcp_http_url: str = "http://127.0.0.1:8001/mcp"
    tasks_db_path: str = "./data/tasks.db"
    # Role is a property of the server process, never a tool argument the model can set.
    mcp_actor_id: str = "demo-employee"
    mcp_actor_role: str = "employee"
    leave_confirm_ttl_seconds: int = Field(default=900, ge=1, le=86_400)

    @model_validator(mode="after")
    def _normalize(self) -> "Settings":
        self.llm_mode = self.llm_mode.strip().lower()
        self.embeddings_provider = self.embeddings_provider.strip().lower()
        self.mcp_transport = self.mcp_transport.strip().lower()
        if self.llm_mode not in {"auto", "openrouter", "openai", "anthropic", "heuristic"}:
            raise ValueError("LLM_MODE must be auto, openrouter, openai, anthropic, or heuristic")
        self.llm_fallback = self.llm_fallback.strip().lower()
        if self.llm_fallback not in {"none", "heuristic"}:
            raise ValueError("LLM_FALLBACK must be none or heuristic")
        self.log_format = self.log_format.strip().lower()
        if self.log_format not in {"json", "text"}:
            raise ValueError("LOG_FORMAT must be json or text")
        if self.embeddings_provider not in {"fastembed", "lexical"}:
            raise ValueError("EMBEDDINGS_PROVIDER must be fastembed or lexical")
        if self.mcp_transport not in {"stdio", "http"}:
            raise ValueError("MCP_TRANSPORT must be stdio or http")
        self.retrieval_mode = self.retrieval_mode.strip().lower()
        self.reranker = self.reranker.strip().lower()
        if self.retrieval_mode not in {"dense", "hybrid"}:
            raise ValueError("RETRIEVAL_MODE must be dense or hybrid")
        if self.reranker not in {"none", "lexical", "colbert"}:
            raise ValueError("RERANKER must be none, lexical, or colbert")
        self.mcp_actor_role = self.mcp_actor_role.strip().lower()
        self.mcp_actor_id = self.mcp_actor_id.strip() or "demo-employee"
        if self.mcp_actor_role not in {"employee", "manager", "admin"}:
            raise ValueError("MCP_ACTOR_ROLE must be employee, manager, or admin")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        self.chroma_path = _absolute(self.chroma_path)
        self.tasks_db_path = _absolute(self.tasks_db_path)
        return self

    @field_validator("llm_input_usd_per_million", "llm_output_usd_per_million", mode="before")
    @classmethod
    def _blank_price(cls, value: object) -> object:
        if value is None or value == "":
            return None
        return value

    @property
    def resolved_llm_mode(self) -> str:
        if self.llm_mode == "auto":
            if self.openrouter_api_key.strip():
                return "openrouter"
            if self.openai_api_key.strip():
                return "openai"
            if self.anthropic_api_key.strip():
                return "anthropic"
            return "heuristic"
        return self.llm_mode
