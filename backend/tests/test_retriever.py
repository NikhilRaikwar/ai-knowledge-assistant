from pathlib import Path

from app.rag.embeddings import LexicalEmbeddings
from app.rag.models import VectorRecord
from app.rag.retriever import Retriever
from app.rag.vectorstore import ChromaVectorStore, ScoredMatch


class _StubStore:
    def __init__(self, matches: list[ScoredMatch]) -> None:
        self.matches = matches
        self.requested_k = 0

    def similarity_search(self, embedding: list[float], k: int) -> list[ScoredMatch]:
        self.requested_k = k
        return self.matches[:k]

    def count(self) -> int:
        return len(self.matches)


def test_retriever_applies_top_k_and_threshold() -> None:
    store = _StubStore(
        [
            ScoredMatch("keep me", 0.91, {"filename": "hr.txt", "page": 3, "chunk_index": 1}),
            ScoredMatch("too weak", 0.2, {"filename": "other.txt", "page": 1, "chunk_index": 0}),
            ScoredMatch("not requested", 0.99, {"filename": "late.txt", "page": 9, "chunk_index": 4}),
        ]
    )
    retriever = Retriever(LexicalEmbeddings(), store, k=2, threshold=0.35)
    hits = retriever.retrieve("annual leave")

    assert store.requested_k == 2
    assert len(hits) == 1
    assert hits[0].text == "keep me"
    assert hits[0].filename == "hr.txt"
    assert hits[0].page == 3
    assert hits[0].score == 0.91


def test_empty_store_returns_nothing(tmp_path: Path) -> None:
    store = ChromaVectorStore(str(tmp_path / "chroma"))
    retriever = Retriever(LexicalEmbeddings(), store, k=4, threshold=0.35)
    assert retriever.retrieve("annual leave") == []


def test_chroma_ranks_the_annual_leave_chunk_highest(tmp_path: Path) -> None:
    embeddings = LexicalEmbeddings()
    store = ChromaVectorStore(str(tmp_path / "chroma"))
    passages = [
        ("Code of conduct. Harassment and retaliation are grounds for dismissal.", "conduct.txt", 1),
        (
            "Annual leave policy. Full-time employees receive 22 working days of annual leave each calendar year.",
            "hr_policy.txt",
            2,
        ),
        ("Sick leave. Employees receive 10 days of paid sick leave each calendar year.", "hr_policy.txt", 3),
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
    question = "What is our company's annual leave policy?"
    ranked = Retriever(embeddings, store, k=4, threshold=0.0).retrieve(question)
    noise = Retriever(embeddings, store, k=4, threshold=0.0).retrieve("quantum photonics waveguide laser")

    assert ranked
    assert "22 working days" in ranked[0].text
    assert ranked[0].filename == "hr_policy.txt"
    assert ranked[0].page == 2
    assert noise[0].score < ranked[0].score

    midpoint = (noise[0].score + ranked[0].score) / 2
    assert Retriever(embeddings, store, k=4, threshold=midpoint).retrieve("quantum photonics waveguide laser") == []
    kept = Retriever(embeddings, store, k=4, threshold=midpoint).retrieve(question)
    assert kept and "22 working days" in kept[0].text
