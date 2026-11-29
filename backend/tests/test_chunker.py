from app.rag.chunker import chunk_pages


def test_chunks_overlap_and_keep_page_metadata() -> None:
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    text = "".join(alphabet[index % 26] for index in range(2000))
    chunks = chunk_pages([(1, text)], filename="notes.txt", doc_id="doc-1", size=800, overlap=120)

    assert len(chunks) >= 3
    assert chunks[0].text == text[:800]
    assert chunks[1].text[:120] == chunks[0].text[-120:]
    for chunk in chunks:
        assert len(chunk.text) <= 800
        assert chunk.filename == "notes.txt"
        assert chunk.page == 1
        assert chunk.doc_id == "doc-1"
    assert chunks[0].chunk_index == 0
    assert chunks[1].chunk_index == 1


def test_prefers_paragraph_break() -> None:
    text = ("A" * 500) + "\n\n" + ("B" * 500)
    chunks = chunk_pages([(2, text)], filename="policy.txt", doc_id="doc-2", size=800, overlap=120)

    assert chunks[0].text == "A" * 500
    assert chunks[0].page == 2
    assert chunks[-1].text.endswith("B")


def test_short_text_is_one_chunk() -> None:
    chunks = chunk_pages([(1, "Annual leave is 22 days.")], filename="a.txt", doc_id="d", size=800, overlap=120)
    assert len(chunks) == 1
    assert chunks[0].text == "Annual leave is 22 days."


def test_empty_page_is_skipped() -> None:
    chunks = chunk_pages([(1, "   "), (2, "Hello.")], filename="a.txt", doc_id="d", size=800, overlap=120)
    assert len(chunks) == 1
    assert chunks[0].page == 2


def test_rejects_overlap_that_does_not_advance() -> None:
    try:
        chunk_pages([(1, "hello")], filename="a.txt", doc_id="d", size=100, overlap=100)
    except ValueError as exc:
        assert "overlap" in str(exc)
    else:
        raise AssertionError("expected ValueError")
