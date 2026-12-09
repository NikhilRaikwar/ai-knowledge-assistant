"""Ranking and answer metrics.

Recall and MRR treat a chunk as relevant when it contains a gold evidence
string (and, when the question names a file, that file). Abstention is the
fixed not-found sentence. Citation correctness requires every ``[file, page]``
in the answer to be one of the retrieved chunks that actually contain the
evidence. Lexical support is the fraction of content words in the answer that
also occur in those cited chunks. It is not a natural-language entailment judge.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.constants import NOT_FOUND_MESSAGE
from app.rag.tokenize import tokenize

_CITATION = re.compile(r"\[([^\[\]\n]+?), page (\d+)\]")
_SUPPORT_STOP = frozenset(
    """
    a an the of and or to for in on at by from with as is are was were be been
    being it this that these those we our you your they their i me my what which
    who whom how when where why do does did not no nor but if then than so such
    into over under about up out us according accordingto sources
    """.split()
)


def citations(answer: str) -> list[tuple[str, int]]:
    return [(match.group(1).strip(), int(match.group(2))) for match in _CITATION.finditer(answer)]


def is_relevant(filename: str, text: str, question: dict) -> bool:
    expected = question.get("filename")
    if expected and filename != expected:
        return False
    folded = text.casefold()
    return any(str(evidence).casefold() in folded for evidence in question.get("evidence") or [])


def flags_for(hits: Sequence[object], question: dict) -> list[bool]:
    return [is_relevant(hit.filename, hit.text, question) for hit in hits]  # type: ignore[attr-defined]


def recall_at(flags: Sequence[bool], k: int) -> float:
    return 1.0 if any(flags[:k]) else 0.0


def reciprocal_rank(flags: Sequence[bool]) -> float:
    for index, flag in enumerate(flags, start=1):
        if flag:
            return 1.0 / index
    return 0.0


def abstained(answer: str, hit_count: int) -> bool:
    return hit_count == 0 or answer.strip() == NOT_FOUND_MESSAGE


def citation_correct(answer: str, hits: Sequence[object], question: dict) -> bool:
    found = citations(answer)
    if not found:
        return False
    good = {
        (hit.filename, hit.page)  # type: ignore[attr-defined]
        for hit in hits
        if is_relevant(hit.filename, hit.text, question)  # type: ignore[attr-defined]
    }
    return all(item in good for item in found)


def lexical_support(answer: str, hits: Sequence[object]) -> float | None:
    cited = {(name, page) for name, page in citations(answer)}
    source_tokens = set()
    for hit in hits:
        if (hit.filename, hit.page) in cited:  # type: ignore[attr-defined]
            source_tokens.update(tokenize(hit.text))  # type: ignore[attr-defined]
    tokens = [token for token in tokenize(_CITATION.sub(" ", answer)) if token not in _SUPPORT_STOP and len(token) > 2]
    if not tokens:
        return None
    return sum(1 for token in tokens if token in source_tokens) / len(tokens)


def evidence_in_answer(answer: str, question: dict) -> bool:
    folded = answer.casefold()
    return any(str(evidence).casefold() in folded for evidence in question.get("evidence") or [])


def mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)
