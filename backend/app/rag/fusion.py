"""Reciprocal rank fusion.

Cormack, Clarke, and Buettcher, SIGIR 2009. Rank is 1-based. A document
missing from a list contributes nothing for that list, which is what we want
when BM25 and dense search disagree about the candidate pool.
"""

from __future__ import annotations


def reciprocal_rank_fusion(rankings: list[list[str]], *, k: int = 60) -> list[tuple[str, float]]:
    if k < 1:
        raise ValueError("rrf k must be >= 1")
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)
