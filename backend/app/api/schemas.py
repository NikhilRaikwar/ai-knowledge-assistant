"""Request and response models for the mobile client."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def _clean(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message is empty")
        if len(cleaned) > 4000:
            raise ValueError("Message is too long")
        return cleaned


class Source(BaseModel):
    filename: str
    page: int
    snippet: str


class ToolCall(BaseModel):
    name: str
    args: dict[str, Any]
    result: Any


class TraceSpanOut(BaseModel):
    name: str
    latency_ms: float
    attributes: dict[str, Any] = Field(default_factory=dict)


class TraceOut(BaseModel):
    spans: list[TraceSpanOut]
    latency_ms: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    tokens_estimated: bool = False
    estimated_cost_usd: float | None = None
    cost_note: str | None = None


class ChatResponse(BaseModel):
    answer: str
    route: Literal["rag", "tool", "direct"]
    reason: str
    sources: list[Source]
    tool_calls: list[ToolCall]
    trace: TraceOut | None = None


class DocumentOut(BaseModel):
    id: str
    filename: str
    chunk_count: int
    uploaded_at: str


class DocumentList(BaseModel):
    documents: list[DocumentOut]


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None = None
    due_date: str | None = None
    created_at: str


class TaskList(BaseModel):
    tasks: list[TaskOut]


class HealthResponse(BaseModel):
    status: str
    llm_mode: str
    model: str
    embeddings: str
    embedding_model: str
    vector_store: str
    mcp_transport: str
    retrieval_mode: str
    reranker: str
    documents: int = Field(description="Number of uploaded documents, not chunks")
