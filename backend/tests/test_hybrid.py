"""Hybrid retrieval: BM25 rescues a rare identifier that dense search ranks last."""

from pathlib import Path

from app.rag.bm25 import BM25Index
from app.rag.fusion import reciprocal_rank_fusion
from app.rag.models import VectorRecord
from app.rag.rerank import IdentityReranker, LexicalReranker
from app.rag.retriever import Retriever
from app.rag.vectorstore import ChromaVectorStore


class _FixedEmbeddings:
    """Query sits on the distractor. The chunk with the rare id is orthogonal."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            if "QX-4491" in text:
                vectors.append([0.0, 1.0, 0.0, 0.0])
            elif "cafeteria" in text:
                vectors.append([0.0, 0.0, 1.0, 0.0])
            else:
                vectors.append([1.0, 0.0, 0.0, 0.0])
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0, 0.0]


def _store(tmp_path: Path) -> tuple[ChromaVectorStore, _FixedEmbeddings]:
    embeddings = _FixedEmbeddings()
    store = ChromaVectorStore(str(tmp_path / "chroma"))
    passages = [
        ("The warehouse stores general supplies and spare tools for the team.", "ops.txt", 1),
        ("Asset QX-4491 is kept in cabinet 12.", "assets.txt", 4),
        ("The cafeteria serves lunch from noon until two.", "ops.txt", 2),
    ]
    vectors = embeddings.embed_documents([text for text, _name, _page in passages])
    store.add(
        [
            VectorRecord(
                id=f"doc:{index}",
                text=text,
                embedding=vector,
                metadata={"doc_id": "doc", "filename": name, "page": page, "chunk_index": index, "uploaded_at": "t"},
            )
            for index, ((text, name, page), vector) in enumerate(zip(passages, vectors, strict=True))
        ]
    )
    return store, embeddings


def test_bm25_ranks_the_rare_identifier_first() -> None:
    index = BM25Index(
        ["a", "b"],
        ["general supplies and spare tools", "Asset QX-4491 is kept in cabinet 12."],
    )
    ranked = index.search("Where is asset QX-4491 stored?", 2)
    assert ranked[0][0] == "b"
    assert {"qx", "4491"} <= set(index.rare_terms("Where is asset QX-4491 stored?", 0.10))


def test_rrf_prefers_a_document_both_lists_agree_on() -> None:
    fused = reciprocal_rank_fusion([["wrong", "right"], ["right"]], k=60)
    scores = dict(fused)
    assert scores["right"] > scores["wrong"]


def test_lexical_reranker_prefers_a_tight_phrase() -> None:
    reranker = LexicalReranker()
    query = "annual leave blackout"
    scattered = "annual " + ("report " * 40) + "leave " + ("policy " * 40) + "blackout"
    phrase = "The annual leave blackout is in March."
    scores = reranker.score(query, [scattered, phrase])
    assert scores[1] > scores[0]


def test_identity_reranker_preserves_order() -> None:
    scores = IdentityReranker().score("query", ["a", "b", "c"])
    assert scores == [3.0, 2.0, 1.0]


def test_dense_mode_still_ranks_the_distractor_first(tmp_path: Path) -> None:
    store, embeddings = _store(tmp_path)
    hits = Retriever(embeddings, store, k=3, threshold=0.0, mode="dense").retrieve("Where is asset QX-4491 stored?")
    assert hits
    assert "QX-4491" not in hits[0].text
    assert hits[0].dense_score == hits[0].score


def test_hybrid_promotes_the_rare_identifier(tmp_path: Path) -> None:
    store, embeddings = _store(tmp_path)
    query = "Where is asset QX-4491 stored?"
    hits = Retriever(
        embeddings,
        store,
        k=3,
        threshold=0.0,
        mode="hybrid",
        candidate_k=5,
        rerank_k=3,
        reranker=IdentityReranker(),
    ).retrieve(query)
    assert hits[0].text.startswith("Asset QX-4491")
    assert hits[0].filename == "assets.txt"
    assert hits[0].page == 4
    assert hits[0].bm25_score is not None and hits[0].bm25_score > 0

    # The cosine cutoff would hide QX-4491 (its dense score is ~0) and keep the
    # distractor. The rare-term rescue puts the identifier back.
    rescued = Retriever(
        embeddings,
        store,
        k=3,
        threshold=0.95,
        mode="hybrid",
        candidate_k=5,
        rerank_k=3,
        reranker=LexicalReranker(),
    ).retrieve(query)
    assert any("QX-4491" in hit.text for hit in rescued)
    dense_only = Retriever(embeddings, store, k=3, threshold=0.95, mode="dense").retrieve(query)
    assert all("QX-4491" not in hit.text for hit in dense_only)


def test_missing_long_term_disables_lexical_rescue(tmp_path: Path) -> None:
    class _Orthogonal:
        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [[1.0, 0.0] for _ in texts]

        def embed_query(self, text: str) -> list[float]:
            return [0.0, 1.0]

    embeddings = _Orthogonal()
    store = ChromaVectorStore(str(tmp_path / "chroma"))
    text = "Annual leave policy. Full-time employees receive 22 working days."
    store.add(
        [
            VectorRecord(
                id="doc:0",
                text=text,
                embedding=embeddings.embed_documents([text])[0],
                metadata={"doc_id": "doc", "filename": "hr_policy.txt", "page": 1, "chunk_index": 0, "uploaded_at": "t"},
            )
        ]
    )
    hits = Retriever(
        embeddings,
        store,
        k=4,
        threshold=0.95,
        mode="hybrid",
        reranker=IdentityReranker(),
    ).retrieve("What is the sabbatical policy for astronauts?")
    assert hits == []
