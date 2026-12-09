"""Okapi BM25 over the chunks already stored for dense search.

Each distinct query term contributes once. IDF uses the standard Lucene-style
floor so a term that appears in every chunk does not go negative:

    idf(t) = log(1 + (N - df + 0.5) / (df + 0.5))
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Sequence

from app.rag.tokenize import tokenize


class BM25Index:
    def __init__(self, ids: Sequence[str], texts: Sequence[str], *, k1: float = 1.5, b: float = 0.75) -> None:
        if len(ids) != len(texts):
            raise ValueError("ids and texts must be the same length")
        self.ids = list(ids)
        self.k1 = k1
        self.b = b
        self.docs = [tokenize(text) for text in texts]
        self.n = len(self.docs)
        self.df: dict[str, int] = {}
        self.tfs: list[dict[str, int]] = []
        self.lengths: list[int] = []
        for tokens in self.docs:
            counts = Counter(tokens)
            self.tfs.append(dict(counts))
            self.lengths.append(len(tokens))
            for term in counts:
                self.df[term] = self.df.get(term, 0) + 1
        self.avgdl = (sum(self.lengths) / self.n) if self.n else 0.0

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        if self.n == 0 or k <= 0 or self.avgdl <= 0:
            return []
        scores = [0.0] * self.n
        for term in set(tokenize(query)):
            df = self.df.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))
            for index, tf_map in enumerate(self.tfs):
                freq = tf_map.get(term, 0)
                if freq == 0:
                    continue
                length = self.lengths[index] or 1
                denom = freq + self.k1 * (1.0 - self.b + self.b * length / self.avgdl)
                scores[index] += idf * (freq * (self.k1 + 1.0) / denom)
        ranked = [(self.ids[index], score) for index, score in enumerate(scores) if score > 0.0]
        ranked.sort(key=lambda item: item[1], reverse=True)
        return ranked[:k]

    def rare_terms(self, query: str, df_fraction: float) -> list[str]:
        """Query terms that are present, but not so common that they match everything.

        A term that is absent from the corpus is not rare; it cannot rescue a chunk.
        The cap is at least one chunk, so a unique identifier still qualifies on a
        tiny index. ``df_fraction`` is a prior, not a value fit on the eval set.
        """
        if self.n == 0:
            return []
        cap = max(1, int(df_fraction * self.n))
        found: list[str] = []
        seen: set[str] = set()
        for term in tokenize(query):
            if term in seen:
                continue
            seen.add(term)
            df = self.df.get(term, 0)
            if 0 < df <= cap:
                found.append(term)
        return found
