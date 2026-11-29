"""Top-k similarity search with a relevance cutoff."""

from __future__ import annotations

from app.rag.embeddings import Embeddings
from app.rag.models import RetrievedChunk
from app.rag.vectorstore import VectorStore


class Retriever:
    def __init__(
        self,
        embeddings: Embeddings,
        store: VectorStore,
        *,
        k: int = 4,
        threshold: float = 0.35,
    ) -> None:
        self.embeddings = embeddings
        self.store = store
        self.k = k
        self.threshold = threshold

    def retrieve(self, query: str) -> list[RetrievedChunk]:
        if self.store.count() == 0:
            return []
        embedding = self.embeddings.embed_query(query)
        matches = self.store.similarity_search(embedding, self.k)
        chunks: list[RetrievedChunk] = []
        for match in matches:
            if match.score < self.threshold:
                continue
            metadata = match.metadata
            chunks.append(
                RetrievedChunk(
                    text=match.text,
                    filename=str(metadata.get("filename", "")),
                    page=int(metadata.get("page", 1)),
                    score=match.score,
                    chunk_index=int(metadata.get("chunk_index", 0)),
                )
            )
        return chunks
