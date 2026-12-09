"""Shared tokenizer for BM25 and the lexical reranker.

Alphanumeric tokens of length two or more. Case is folded. This is
intentionally the same definition everywhere a sparse score is computed so
the eval and the API cannot drift apart.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [token for token in _TOKEN.findall(text.lower()) if len(token) >= 2]
