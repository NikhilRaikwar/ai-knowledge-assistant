"""Runtime settings loaded from the environment and an optional root .env file."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, model_validator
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
    llm_mode: str = "auto"

    embeddings_provider: str = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    chroma_path: str = "./data/chroma"
    # Tuned for BAAI/bge-small-en-v1.5 cosine similarity. On-topic handbook
    # chunks land around 0.70-0.85; unrelated questions land around 0.40-0.58.
    relevance_threshold: float = 0.70
    top_k: int = Field(default=4, ge=1, le=20)
    chunk_size: int = Field(default=800, ge=200, le=4000)
    chunk_overlap: int = Field(default=120, ge=0, le=1000)

    mcp_transport: str = "stdio"
    mcp_http_url: str = "http://127.0.0.1:8001/mcp"
    tasks_db_path: str = "./data/tasks.db"

    @model_validator(mode="after")
    def _normalize(self) -> "Settings":
        self.llm_mode = self.llm_mode.strip().lower()
        self.embeddings_provider = self.embeddings_provider.strip().lower()
        self.mcp_transport = self.mcp_transport.strip().lower()
        if self.llm_mode not in {"auto", "openrouter", "heuristic"}:
            raise ValueError("LLM_MODE must be auto, openrouter, or heuristic")
        if self.embeddings_provider not in {"fastembed", "lexical"}:
            raise ValueError("EMBEDDINGS_PROVIDER must be fastembed or lexical")
        if self.mcp_transport not in {"stdio", "http"}:
            raise ValueError("MCP_TRANSPORT must be stdio or http")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        self.chroma_path = _absolute(self.chroma_path)
        self.tasks_db_path = _absolute(self.tasks_db_path)
        return self

    @property
    def resolved_llm_mode(self) -> str:
        if self.llm_mode == "auto":
            return "openrouter" if self.openrouter_api_key.strip() else "heuristic"
        return self.llm_mode
