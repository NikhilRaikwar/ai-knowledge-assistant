"""Eval helpers: gold snippets, metric math, and the LLM response cache."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.cache import CacheMiss, CachingLLM, DiskCache
from eval.metrics import mean, recall_at, reciprocal_rank

ROOT = Path(__file__).resolve().parents[2]


def test_question_set_covers_the_corpus() -> None:
    questions = [
        json.loads(line)
        for line in (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(questions) >= 40
    assert sum(not item["answerable"] for item in questions) >= 8
    assert len({item["id"] for item in questions}) == len(questions)
    for question in questions:
        if not question["answerable"]:
            assert question["evidence"] == []
            continue
        text = (ROOT / "eval" / "corpus" / question["filename"]).read_text(encoding="utf-8")
        assert any(evidence in text for evidence in question["evidence"]), question["id"]


def test_recall_and_mrr_math() -> None:
    assert recall_at([False, True, False], 1) == 0.0
    assert recall_at([False, True, False], 2) == 1.0
    assert reciprocal_rank([False, False, True]) == pytest.approx(1 / 3)
    assert reciprocal_rank([False, False]) == 0.0
    assert mean([]) is None
    assert mean([1.0, 0.0]) == 0.5


def test_llm_cache_replays_and_cache_only_misses(tmp_path: Path) -> None:
    class Inner:
        def __init__(self) -> None:
            self.calls = 0

        def complete(self, *, purpose: str, system: str, user: str) -> str:
            self.calls += 1
            return "from-model"

    inner = Inner()
    path = tmp_path / "judge.jsonl"
    first = CachingLLM(inner, DiskCache(path), model="judge", cache_only=False)
    assert first.complete(purpose="judge", system="sys", user="q") == "from-model"
    second = CachingLLM(inner, DiskCache(path), model="judge", cache_only=True)
    assert second.complete(purpose="judge", system="sys", user="q") == "from-model"
    assert inner.calls == 1
    assert second.hits == 1
    with pytest.raises(CacheMiss):
        second.complete(purpose="judge", system="sys", user="a different prompt")
