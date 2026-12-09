"""Run the Folio eval and optionally compare it to a recorded result file.

Ranking metrics use no cosine cutoff, so they measure order rather than the
handbook threshold. Gated metrics use the shipped 0.70 cutoff. That cutoff was
chosen for BGE on the sample handbook. It was not fit on this question set.
Applying it to lexical embeddings is reported, and it is not a product claim.

The answerer in this command is the deterministic heuristic. It quotes a
retrieved sentence. It is not a hosted model. LLM-judge faithfulness stays
null unless --judge live is used with a configured key, or --judge cache hits
a previously stored completion. This command never fabricates those scores.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.constants import NOT_FOUND_MESSAGE  # noqa: E402
from app.llm import HeuristicLLM  # noqa: E402
from app.rag.embeddings import build_embeddings  # noqa: E402
from app.rag.indexer import index_document  # noqa: E402
from app.rag.rerank import IdentityReranker, LexicalReranker  # noqa: E402
from app.rag.retriever import Retriever  # noqa: E402
from app.rag.vectorstore import ChromaVectorStore  # noqa: E402
from eval.metrics import (  # noqa: E402
    abstained,
    citation_correct,
    evidence_in_answer,
    flags_for,
    is_relevant,
    lexical_support,
    mean,
    recall_at,
    reciprocal_rank,
)

RANKING_K = 20
ANSWER_K = 4
GATED_THRESHOLD = 0.70
MODES = ("dense", "hybrid_rrf", "hybrid_lexical")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Evaluate Folio retrieval and answers.")
    parser.add_argument("--embeddings", choices=("lexical", "fastembed"), default="lexical")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--check", type=Path, default=None)
    parser.add_argument("--tolerance", type=float, default=0.0)
    parser.add_argument("--judge", choices=("off", "cache", "live"), default="off")
    parser.add_argument("--cache", type=Path, default=ROOT / "eval" / "cache" / "judge.jsonl")
    parser.add_argument("--colbert", action="store_true", help="Also score a ColBERT reranker. Downloads weights.")
    args = parser.parse_args(argv)

    questions = _load_questions(ROOT / "eval" / "questions.jsonl")
    _require_question_set(questions)
    embedder_name, model_name, embeddings = _embeddings(args.embeddings)
    modes = list(MODES)
    if args.colbert:
        modes.append("hybrid_colbert")

    with tempfile.TemporaryDirectory(prefix="folio-eval-") as directory:
        store = ChromaVectorStore(str(Path(directory) / "chroma"))
        for path in sorted((ROOT / "eval" / "corpus").glob("*.txt")):
            index_document(
                filename=path.name,
                data=path.read_bytes(),
                embeddings=embeddings,
                store=store,
                chunk_size=800,
                chunk_overlap=120,
            )
        chunks = store.list_chunks()
        _require_gold_in_index(questions, chunks)
        report = _evaluate(questions, embeddings, store, modes)
    report["embedder"] = embedder_name
    report["embedding_model"] = model_name
    report["chunk_count"] = len(chunks)
    report["corpus_files"] = len(list((ROOT / "eval" / "corpus").glob("*.txt")))
    report["question_count"] = len(questions)
    report["answerer"] = "heuristic"
    report["judge"] = {
        "status": "not_run",
        "reason": (
            "No provider was called. Lexical support below is token overlap, not an LLM judge. "
            "A cached or live judge needs a provider key and is intentionally absent from this file."
        ),
    }
    if args.judge != "off":
        report["judge"] = {
            "status": "not_attached",
            "reason": (
                f"Judge mode {args.judge} was requested (cache {args.cache}). "
                "This command records metrics, not the answer text a judge would score, and it will not invent faithfulness numbers. "
                "eval.cache.CachingLLM is covered by the test suite for when a live judge is added."
            ),
        }
    report["recorded_on"] = {"python": platform.python_version(), "system": platform.platform()}
    report["hyperparameters"] = {
        "ranking_k": RANKING_K,
        "answer_k": ANSWER_K,
        "gated_threshold": GATED_THRESHOLD,
        "candidate_k": 20,
        "rerank_k": 8,
        "rrf_k": 60,
        "bm25_k1": 1.5,
        "bm25_b": 0.75,
        "bm25_rescue_df_fraction": 0.10,
        "missing_term_length": 8,
        "chunk_size": 800,
        "chunk_overlap": 120,
    }
    report["notes"] = [
        "Ranking metrics ignore the cosine cutoff.",
        "The 0.70 gate is the pre-existing BGE handbook cutoff. It was not selected on this question set.",
        "Lexical support is token overlap with the cited chunk, not an NLI or LLM judge.",
        "The heuristic answerer quotes a retrieved sentence. Hosted-model quality is not claimed here.",
    ]

    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    output = args.output or (ROOT / "eval" / "results" / f"{embedder_name}.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    print(output)
    _print_summary(report)
    if args.check is not None:
        expected = json.loads(args.check.read_text(encoding="utf-8"))
        _compare(report, expected, args.tolerance)


def _embeddings(kind: str):
    if kind == "lexical":
        return "lexical", "lexical-hash", build_embeddings("lexical", "lexical-hash")
    return "bge-small", "BAAI/bge-small-en-v1.5", build_embeddings("fastembed", "BAAI/bge-small-en-v1.5")


def _load_questions(path: Path) -> list[dict]:
    questions = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            questions.append(json.loads(line))
    return questions


def _require_question_set(questions: list[dict]) -> None:
    if len(questions) < 40:
        raise SystemExit(f"expected at least 40 questions, found {len(questions)}")
    unanswerable = [item for item in questions if not item["answerable"]]
    if len(unanswerable) < 8:
        raise SystemExit(f"expected at least 8 unanswerable questions, found {len(unanswerable)}")
    ids = [item["id"] for item in questions]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate question id")


def _require_gold_in_index(questions: list[dict], chunks: list) -> None:
    missing = []
    for question in questions:
        if not question["answerable"]:
            continue
        found = any(is_relevant(chunk.metadata.get("filename", ""), chunk.text, question) for chunk in chunks)
        if not found:
            missing.append(question["id"])
    if missing:
        raise SystemExit("gold evidence was not contained in any indexed chunk: " + ", ".join(missing))


def _evaluate(questions: list[dict], embeddings: object, store: ChromaVectorStore, modes: list[str]) -> dict:
    built = {name: _retriever(name, embeddings, store) for name in modes}
    answerer = HeuristicLLM()
    per_mode: dict[str, dict] = {}
    for name, retriever in built.items():
        per_mode[name] = _score_mode(questions, retriever, answerer)
    return {"modes": per_mode}


def _retriever(name: str, embeddings: object, store: ChromaVectorStore) -> Retriever:
    shared = dict(
        k=RANKING_K,
        threshold=0.0,
        candidate_k=20,
        rerank_k=8,
        rrf_k=60,
        bm25_k1=1.5,
        bm25_b=0.75,
        df_fraction=0.10,
    )
    if name == "dense":
        return Retriever(embeddings, store, mode="dense", **shared)
    if name == "hybrid_rrf":
        return Retriever(embeddings, store, mode="hybrid", reranker=IdentityReranker(), **shared)
    if name == "hybrid_lexical":
        return Retriever(embeddings, store, mode="hybrid", reranker=LexicalReranker(), **shared)
    if name == "hybrid_colbert":
        return Retriever(
            embeddings,
            store,
            mode="hybrid",
            reranker_name="colbert",
            strict_reranker=True,
            **shared,
        )
    raise ValueError(name)


def _score_mode(questions: list[dict], retriever: Retriever, answerer: HeuristicLLM) -> dict:
    rows = []
    for question in questions:
        ranked = retriever.retrieve(question["question"], k=RANKING_K, threshold=0.0)
        gated = retriever.retrieve(question["question"], k=ANSWER_K, threshold=GATED_THRESHOLD)
        top = ranked[:ANSWER_K]
        rows.append(
            {
                "question": question,
                "ranked_flags": flags_for(ranked, question) if question["answerable"] else [],
                "top_answer": _answer(answerer, question["question"], top),
                "top_hits": top,
                "gated_answer": _answer(answerer, question["question"], gated),
                "gated_hits": gated,
                "gated_flags": flags_for(gated, question) if question["answerable"] else [],
            }
        )
    return {
        "test": _aggregate(rows, "test"),
        "dev": _aggregate(rows, "dev"),
        "all": _aggregate(rows, None),
    }


def _answer(answerer: HeuristicLLM, question: str, hits: list) -> str:
    if not hits:
        return NOT_FOUND_MESSAGE
    context = "\n\n".join(f"[{hit.filename}, page {hit.page}]\n{hit.text}" for hit in hits)
    return answerer.complete(purpose="rag", system="", user=f"Question:\n{question}\n\nContext:\n{context}")


def _aggregate(rows: list[dict], split: str | None) -> dict:
    chosen = [row for row in rows if split is None or row["question"]["split"] == split]
    answerable = [row for row in chosen if row["question"]["answerable"]]
    unanswerable = [row for row in chosen if not row["question"]["answerable"]]
    ranking = {
        "n": len(answerable),
        "recall@1": _rate([recall_at(row["ranked_flags"], 1) for row in answerable]),
        "recall@4": _rate([recall_at(row["ranked_flags"], 4) for row in answerable]),
        "recall@8": _rate([recall_at(row["ranked_flags"], 8) for row in answerable]),
        "mrr": _rate([reciprocal_rank(row["ranked_flags"]) for row in answerable]),
    }
    return {
        "n": len(chosen),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "ranking": ranking,
        "answers_top4": _answer_block(answerable, "top_hits", "top_answer"),
        "gated_0.70": {
            **_answer_block(answerable, "gated_hits", "gated_answer"),
            "system_recall@4": _rate([recall_at(row["gated_flags"], 4) for row in answerable]),
            "abstention_accuracy": _abstention(unanswerable, "gated_hits", "gated_answer"),
        },
        "by_kind": _by_kind(answerable),
    }


def _answer_block(rows: list[dict], hits_key: str, answer_key: str) -> dict:
    answered = [row for row in rows if not abstained(row[answer_key], len(row[hits_key]))]
    citation_values = [
        1.0 if citation_correct(row[answer_key], row[hits_key], row["question"]) else 0.0 for row in answered
    ]
    support_values = [
        value
        for row in answered
        if (value := lexical_support(row[answer_key], row[hits_key])) is not None
    ]
    evidence_values = [1.0 if evidence_in_answer(row[answer_key], row["question"]) else 0.0 for row in answered]
    false_abstain = [1.0 if abstained(row[answer_key], len(row[hits_key])) else 0.0 for row in rows]
    return {
        "n_answered": len(answered),
        "false_abstain": _rate(false_abstain),
        "citation_correct": _rate(citation_values),
        "lexical_support": _rate(support_values),
        "evidence_in_answer": _rate(evidence_values),
        "llm_judge_faithfulness": None,
    }


def _abstention(rows: list[dict], hits_key: str, answer_key: str) -> float | None:
    if not rows:
        return None
    correct = [1.0 if abstained(row[answer_key], len(row[hits_key])) else 0.0 for row in rows]
    return _rate(correct)


def _by_kind(rows: list[dict]) -> dict:
    kinds = sorted({row["question"].get("kind", "unspecified") for row in rows})
    report = {}
    for kind in kinds:
        group = [row for row in rows if row["question"].get("kind") == kind]
        report[kind] = {
            "n": len(group),
            "recall@4": _rate([recall_at(row["ranked_flags"], 4) for row in group]),
            "mrr": _rate([reciprocal_rank(row["ranked_flags"]) for row in group]),
        }
    return report


def _rate(values: list[float]) -> float | None:
    value = mean(values)
    if value is None:
        return None
    return round(value, 6)


def _compare(actual: dict, expected: dict, tolerance: float) -> None:
    failures = []
    for mode in MODES:
        for split in ("test",):
            for section, key in (
                ("ranking", "recall@1"),
                ("ranking", "recall@4"),
                ("ranking", "recall@8"),
                ("ranking", "mrr"),
                ("answers_top4", "citation_correct"),
                ("answers_top4", "lexical_support"),
                ("answers_top4", "evidence_in_answer"),
                ("answers_top4", "false_abstain"),
                ("gated_0.70", "abstention_accuracy"),
                ("gated_0.70", "system_recall@4"),
            ):
                left = actual["modes"][mode][split][section][key]
                right = expected["modes"][mode][split][section][key]
                if not _close(left, right, tolerance):
                    failures.append(f"{mode}.{split}.{section}.{key}: actual {left} expected {right}")
    if failures:
        raise SystemExit("eval mismatch:\n" + "\n".join(failures))


def _close(left: object, right: object, tolerance: float) -> bool:
    if left is None or right is None:
        return left is right
    return abs(float(left) - float(right)) <= tolerance


def _print_summary(report: dict) -> None:
    print(f"embedder={report['embedder']} chunks={report['chunk_count']} questions={report['question_count']}")
    for mode, body in report["modes"].items():
        ranking = body["test"]["ranking"]
        gated = body["test"]["gated_0.70"]
        print(
            f"{mode:16} test recall@4={ranking['recall@4']} mrr={ranking['mrr']} "
            f"gated_recall@4={gated['system_recall@4']} abstain={gated['abstention_accuracy']}"
        )


if __name__ == "__main__":
    main()
