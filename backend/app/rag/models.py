"""Data passed between the loader, the vector store, and the agent."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    text: str
    filename: str
    page: int
    chunk_index: int
    doc_id: str


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    filename: str
    page: int
    score: float
    chunk_index: int
    dense_score: float | None = None
    bm25_score: float | None = None


@dataclass(frozen=True)
class VectorRecord:
    id: str
    text: str
    embedding: list[float]
    metadata: dict[str, str | int | float | bool]
