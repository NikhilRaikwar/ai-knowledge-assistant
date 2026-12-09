"""Dense retrieval, and hybrid BM25 + dense with a reranker.

Dense mode is the original path: cosine similarity, then a fixed cutoff.
Hybrid mode is what the API uses by default.

1. Take a candidate pool from dense search and from BM25.
2. Fuse the two rankings with reciprocal rank fusion (k = 60).
3. Rerank the head of that list. The tail keeps its fusion order so a
   gold passage just outside the rerank window is not deleted.
4. Drop a chunk unless its dense score clears the cutoff or it contains a
   rare query term. Rare means the term is in the index and in at most
   ``df_fraction`` of chunks. That is what lets a statute number through
   when the embedding is unsure, without letting the word "policy" pull in
   a random handbook page.

   Lexical rescue is disabled when the query contains an alphanumeric token
   of 8 or more characters that the index has never seen ("sabbatical",
   "astronauts"). A weaker overlapping word is then not evidence. Dense
   similarity can still admit a chunk that clears the cutoff. Eight
   characters is a prior so the handbook's no-match demo still abstains;
   it was not fit on the Wikipedia eval split.

``score`` on a hybrid hit is the rerank score for the head and the fusion
score for the tail. Those two numbers are not probabilities and are not on
one scale. ``dense_score`` is always cosine similarity when we computed one.
"""

from __future__ import annotations

import logging
import time

from app.rag.bm25 import BM25Index
from app.rag.embeddings import Embeddings
from app.rag.fusion import reciprocal_rank_fusion
from app.rag.models import RetrievedChunk
from app.rag.rerank import LexicalReranker, Reranker, build_reranker
from app.rag.tokenize import tokenize
from app.rag.vectorstore import StoredChunk, VectorStore
from app.trace import current_trace

logger = logging.getLogger(__name__)


class Retriever:
    def __init__(
        self,
        embeddings: Embeddings,
        store: VectorStore,
        *,
        k: int = 4,
        threshold: float = 0.35,
        mode: str = "dense",
        candidate_k: int = 20,
        rerank_k: int = 8,
        rrf_k: int = 60,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        df_fraction: float = 0.10,
        reranker_name: str = "lexical",
        reranker_model: str = "answerdotai/answerai-colbert-small-v1",
        reranker: Reranker | None = None,
        strict_reranker: bool = False,
    ) -> None:
        if mode not in {"dense", "hybrid"}:
            raise ValueError(f"Unknown retrieval mode: {mode}")
        self.embeddings = embeddings
        self.store = store
        self.k = k
        self.threshold = threshold
        self.mode = mode
        self.candidate_k = candidate_k
        self.rerank_k = rerank_k
        self.rrf_k = rrf_k
        self.bm25_k1 = bm25_k1
        self.bm25_b = bm25_b
        self.df_fraction = df_fraction
        self.reranker_name = "none" if reranker is not None and getattr(reranker, "name", None) == "none" else reranker_name
        self.reranker = reranker if reranker is not None else build_reranker(reranker_name, reranker_model)
        self.strict_reranker = strict_reranker

    def retrieve(
        self,
        query: str,
        *,
        k: int | None = None,
        threshold: float | None = None,
    ) -> list[RetrievedChunk]:
        limit = self.k if k is None else k
        cutoff = self.threshold if threshold is None else threshold
        started = time.perf_counter()
        error = False
        hits: list[RetrievedChunk] = []
        try:
            if self.mode == "dense":
                hits = self._dense(query, limit, cutoff)
            else:
                hits = self._hybrid(query, limit, cutoff)
            return hits
        except Exception:
            error = True
            raise
        finally:
            trace = current_trace()
            if trace is not None:
                trace.add(
                    "retrieve",
                    (time.perf_counter() - started) * 1000,
                    mode=self.mode,
                    reranker=getattr(self.reranker, "name", self.reranker_name),
                    returned=None if error else len(hits),
                    k=limit,
                    threshold=cutoff,
                )

    def _dense(self, query: str, limit: int, cutoff: float) -> list[RetrievedChunk]:
        if self.store.count() == 0 or limit <= 0:
            return []
        embedding = self.embeddings.embed_query(query)
        matches = self.store.similarity_search(embedding, limit)
        chunks: list[RetrievedChunk] = []
        for match in matches:
            if match.score < cutoff:
                continue
            metadata = match.metadata
            chunks.append(
                RetrievedChunk(
                    text=match.text,
                    filename=str(metadata.get("filename", "")),
                    page=int(metadata.get("page", 1)),
                    score=match.score,
                    chunk_index=int(metadata.get("chunk_index", 0)),
                    dense_score=match.score,
                )
            )
        return chunks

    def _hybrid(self, query: str, limit: int, cutoff: float) -> list[RetrievedChunk]:
        if limit <= 0:
            return []
        stored = self._stored_chunks()
        if not stored:
            return []
        pool = max(self.candidate_k, limit)
        index = BM25Index(
            [chunk.id for chunk in stored],
            [chunk.text for chunk in stored],
            k1=self.bm25_k1,
            b=self.bm25_b,
        )
        embedding = self.embeddings.embed_query(query)
        dense_matches = self.store.similarity_search(embedding, min(pool, len(stored)))
        dense_scores: dict[str, float] = {}
        dense_rank: list[str] = []
        for match in dense_matches:
            if not match.id:
                continue
            dense_scores[match.id] = match.score
            dense_rank.append(match.id)
        sparse_hits = index.search(query, pool)
        sparse_scores = {chunk_id: score for chunk_id, score in sparse_hits}
        fused = reciprocal_rank_fusion([dense_rank, [chunk_id for chunk_id, _score in sparse_hits]], k=self.rrf_k)
        by_id = {chunk.id: chunk for chunk in stored}
        head = [(chunk_id, score) for chunk_id, score in fused if chunk_id in by_id][: self.rerank_k]
        tail = [(chunk_id, score) for chunk_id, score in fused if chunk_id in by_id][self.rerank_k :]
        head_scores = self._score_head(query, [by_id[chunk_id].text for chunk_id, _score in head])
        order = sorted(range(len(head)), key=lambda index: head_scores[index], reverse=True)
        ranked_ids = [head[index][0] for index in order] + [chunk_id for chunk_id, _score in tail]
        stage_score = {chunk_id: head_scores[index] for index, (chunk_id, _score) in enumerate(head)}
        for chunk_id, score in tail:
            stage_score[chunk_id] = score
        rare = [] if _query_names_missing_term(index, query) else index.rare_terms(query, self.df_fraction)
        hits: list[RetrievedChunk] = []
        for chunk_id in ranked_ids:
            chunk = by_id[chunk_id]
            dense_score = dense_scores.get(chunk_id, 0.0)
            if not _admits(chunk.text, dense_score, cutoff, rare):
                continue
            metadata = chunk.metadata
            hits.append(
                RetrievedChunk(
                    text=chunk.text,
                    filename=str(metadata.get("filename", "")),
                    page=int(metadata.get("page", 1)),
                    score=float(stage_score.get(chunk_id, 0.0)),
                    chunk_index=int(metadata.get("chunk_index", 0)),
                    dense_score=dense_score,
                    bm25_score=sparse_scores.get(chunk_id),
                )
            )
            if len(hits) >= limit:
                break
        return hits

    def _stored_chunks(self) -> list[StoredChunk]:
        list_chunks = getattr(self.store, "list_chunks", None)
        if not callable(list_chunks):
            raise RuntimeError("Hybrid retrieval needs a vector store that can list chunks")
        return list(list_chunks())

    def _score_head(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        try:
            scores = list(self.reranker.score(query, texts))
        except Exception:
            if self.strict_reranker:
                raise
            logger.warning("Reranker %s failed; falling back to the lexical reranker", self.reranker_name)
            self.reranker = LexicalReranker()
            self.reranker_name = "lexical"
            scores = list(self.reranker.score(query, texts))
        if len(scores) != len(texts):
            raise RuntimeError("Reranker returned the wrong number of scores")
        return [float(score) for score in scores]


def _query_names_missing_term(index: BM25Index, query: str) -> bool:
    seen: set[str] = set()
    for term in tokenize(query):
        if term in seen or len(term) < 8:
            continue
        seen.add(term)
        if index.df.get(term, 0) == 0:
            return True
    return False


def _admits(text: str, dense_score: float, cutoff: float, rare_terms: list[str]) -> bool:
    if dense_score >= cutoff:
        return True
    present = set(tokenize(text))
    return any(term in present for term in rare_terms)
