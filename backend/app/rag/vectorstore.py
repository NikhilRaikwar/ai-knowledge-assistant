"""Vector store interface and a persistent ChromaDB implementation.

The interface is the swap point: a pgvector store can implement the same
add / similarity_search / list_documents methods without touching the agent.
"""

from __future__ import annotations

from typing import Any, Protocol

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.rag.models import VectorRecord


class ScoredMatch:
    def __init__(
        self,
        text: str,
        score: float,
        metadata: dict[str, Any],
        id: str | None = None,
    ) -> None:
        self.text = text
        self.score = score
        self.metadata = metadata
        self.id = id


class StoredChunk:
    """One indexed chunk, including the id BM25 and fusion need."""

    def __init__(self, id: str, text: str, metadata: dict[str, Any]) -> None:
        self.id = id
        self.text = text
        self.metadata = metadata


class VectorStore(Protocol):
    def add(self, records: list[VectorRecord]) -> None:
        """Store embeddings with their text and metadata."""

    def similarity_search(self, embedding: list[float], k: int) -> list[ScoredMatch]:
        """Return the nearest records. Score is cosine similarity in [0, 1]."""

    def delete_by_filename(self, filename: str) -> None:
        """Remove every chunk belonging to a filename, so a re-upload replaces it."""

    def list_documents(self) -> list[dict[str, Any]]:
        """One row per uploaded document, with a chunk count."""

    def count(self) -> int:
        """Number of stored chunks."""

    def list_chunks(self) -> list[StoredChunk]:
        """Every stored chunk. Hybrid retrieval builds BM25 from this list."""


class ChromaVectorStore:
    def __init__(self, path: str, collection_name: str = "documents") -> None:
        self.path = path
        self.client = chromadb.PersistentClient(
            path=path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add(self, records: list[VectorRecord]) -> None:
        if not records:
            return
        self.collection.add(
            ids=[record.id for record in records],
            embeddings=[record.embedding for record in records],
            documents=[record.text for record in records],
            metadatas=[record.metadata for record in records],
        )

    def similarity_search(self, embedding: list[float], k: int) -> list[ScoredMatch]:
        total = self.collection.count()
        if total == 0 or k <= 0:
            return []
        result = self.collection.query(
            query_embeddings=[embedding],
            n_results=min(k, total),
            include=["documents", "metadatas", "distances"],
        )
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        ids = (result.get("ids") or [[]])[0]
        matches: list[ScoredMatch] = []
        for text, metadata, distance, chunk_id in zip(documents, metadatas, distances, ids, strict=False):
            # Chroma cosine space returns cosine distance (1 - cosine similarity).
            similarity = 1.0 - float(distance)
            matches.append(
                ScoredMatch(
                    text=text or "",
                    score=similarity,
                    metadata=dict(metadata or {}),
                    id=str(chunk_id) if chunk_id is not None else None,
                )
            )
        return matches

    def delete_by_filename(self, filename: str) -> None:
        if self.collection.count() == 0:
            return
        found = self.collection.get(where={"filename": filename})
        ids = found.get("ids") or []
        if ids:
            self.collection.delete(ids=ids)

    def list_documents(self) -> list[dict[str, Any]]:
        if self.collection.count() == 0:
            return []
        found = self.collection.get(include=["metadatas"])
        grouped: dict[str, dict[str, Any]] = {}
        for metadata in found.get("metadatas") or []:
            if not metadata:
                continue
            doc_id = str(metadata.get("doc_id", ""))
            row = grouped.get(doc_id)
            if row is None:
                grouped[doc_id] = {
                    "id": doc_id,
                    "filename": str(metadata.get("filename", "")),
                    "uploaded_at": str(metadata.get("uploaded_at", "")),
                    "chunk_count": 1,
                }
            else:
                row["chunk_count"] += 1
        return sorted(grouped.values(), key=lambda item: str(item["uploaded_at"]), reverse=True)

    def count(self) -> int:
        return int(self.collection.count())

    def list_chunks(self) -> list[StoredChunk]:
        if self.collection.count() == 0:
            return []
        found = self.collection.get(include=["documents", "metadatas"])
        chunks: list[StoredChunk] = []
        for chunk_id, text, metadata in zip(
            found.get("ids") or [],
            found.get("documents") or [],
            found.get("metadatas") or [],
            strict=False,
        ):
            chunks.append(StoredChunk(id=str(chunk_id), text=text or "", metadata=dict(metadata or {})))
        return chunks
