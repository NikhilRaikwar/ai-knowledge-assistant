"""Second-stage rankers.

``lexical`` is the offline reranker: query-term coverage plus a proximity
bonus, so a passage that says the query phrase beats one that merely contains
the same words far apart. It needs no model download, which is why CI uses it.

``colbert`` is late-interaction MaxSim with a small ColBERT model from
fastembed (``answerdotai/answerai-colbert-small-v1`` by default). It is a real
neural reranker. Loading it downloads the weights on first use. If that fails
during a chat request, the retriever can fall back to the lexical reranker.
The eval refuses that fallback so a ColBERT row is never secretly lexical.
"""

from __future__ import annotations

from typing import Protocol

from app.rag.tokenize import tokenize


class Reranker(Protocol):
    name: str

    def score(self, query: str, texts: list[str]) -> list[float]:
        """Higher is better. One score per text, same order as ``texts``."""


class IdentityReranker:
    """Keep the incoming order. Used to measure fusion before any rerank."""

    name = "none"

    def score(self, query: str, texts: list[str]) -> list[float]:
        total = len(texts)
        return [float(total - index) for index in range(total)]


class LexicalReranker:
    name = "lexical"

    def score(self, query: str, texts: list[str]) -> list[float]:
        query_terms = tokenize(query)
        scores: list[float] = []
        for text in texts:
            tokens = tokenize(text)
            present = set(tokens)
            coverage = sum(1.0 for term in query_terms if term in present)
            positions: dict[str, list[int]] = {}
            for index, token in enumerate(tokens):
                positions.setdefault(token, []).append(index)
            proximity = 0.0
            for left, right in zip(query_terms, query_terms[1:]):
                left_at = positions.get(left) or []
                right_at = positions.get(right) or []
                if not left_at or not right_at:
                    continue
                distance = min(abs(a - b) for a in left_at for b in right_at)
                proximity += 1.0 / (1.0 + distance)
            scores.append(coverage * 2.0 + proximity)
        return scores


class ColbertReranker:
    """ColBERT late interaction. Score is the sum of per-query-token max cosine."""

    name = "colbert"

    def __init__(self, model_name: str = "answerdotai/answerai-colbert-small-v1") -> None:
        self.model_name = model_name
        self._model: object | None = None

    def score(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        model = self._load()
        query_tokens = next(iter(model.query_embed(query)))  # type: ignore[attr-defined]
        document_tokens = list(model.embed(texts))  # type: ignore[attr-defined]
        if len(document_tokens) != len(texts):
            raise RuntimeError(
                f"ColBERT returned {len(document_tokens)} vectors for {len(texts)} passages"
            )
        return [_maxsim(query_tokens, document) for document in document_tokens]

    def _load(self) -> object:
        if self._model is None:
            from fastembed import LateInteractionTextEmbedding

            self._model = LateInteractionTextEmbedding(self.model_name)
        return self._model


def build_reranker(name: str, model_name: str) -> Reranker:
    if name == "none":
        return IdentityReranker()
    if name == "lexical":
        return LexicalReranker()
    if name == "colbert":
        return ColbertReranker(model_name)
    raise ValueError(f"Unknown reranker: {name}")


def _maxsim(query_tokens: object, document_tokens: object) -> float:
    import numpy as np

    query = np.asarray(query_tokens, dtype=np.float32)
    document = np.asarray(document_tokens, dtype=np.float32)
    if query.ndim == 1:
        query = query.reshape(1, -1)
    if document.ndim == 1:
        document = document.reshape(1, -1)
    query = query / np.clip(np.linalg.norm(query, axis=1, keepdims=True), 1e-8, None)
    document = document / np.clip(np.linalg.norm(document, axis=1, keepdims=True), 1e-8, None)
    return float((query @ document.T).max(axis=1).sum())
