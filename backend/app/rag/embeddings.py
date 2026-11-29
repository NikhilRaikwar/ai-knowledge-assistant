"""Embedding providers behind one interface.

FastEmbed (BAAI/bge-small-en-v1.5) is the production provider: it is local,
small enough for a free-tier host, and needs no API key. LexicalEmbeddings is
a deterministic hashed bag-of-words used by tests and offline runs. Both
return L2-normalized vectors so cosine distance in the vector store is meaningful.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    """
    a an the of and or to for in on at by from with as is are was were be been
    being it this that these those we our you your they their i me my what which
    who whom how when where why do does did not no nor but if then than so such
    into over under about up out our us
    """.split()
)


class Embeddings(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed passage texts."""

    def embed_query(self, text: str) -> list[float]:
        """Embed a search query."""


class FastEmbedEmbeddings:
    """Local ONNX embeddings via fastembed. The model downloads on first use."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        self.model_name = model_name
        self._model: object | None = None

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load()
        return [vector.tolist() for vector in model.passage_embed(texts)]  # type: ignore[attr-defined]

    def embed_query(self, text: str) -> list[float]:
        model = self._load()
        vector = next(iter(model.query_embed(text)))  # type: ignore[attr-defined]
        return vector.tolist()

    def _load(self) -> object:
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
        return self._model


class LexicalEmbeddings:
    """Hashed bag-of-words. Stable across processes (not Python's salted hash)."""

    def __init__(self, dimensions: int = 4096) -> None:
        # A wide hash keeps test queries from colliding with unrelated chunks.
        # Production embeddings use fastembed and are 384-dimensional.
        self.dimensions = dimensions

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in _TOKEN.findall(text.lower()):
            if token in _STOPWORDS or len(token) < 2:
                continue
            digest = hashlib.md5(token.encode("utf-8")).hexdigest()
            bucket = int(digest[:8], 16) % self.dimensions
            vector[bucket] += 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            return vector
        return [value / norm for value in vector]


def build_embeddings(provider: str, model_name: str) -> Embeddings:
    if provider == "lexical":
        return LexicalEmbeddings()
    if provider == "fastembed":
        return FastEmbedEmbeddings(model_name)
    raise ValueError(f"Unknown embeddings provider: {provider}")
