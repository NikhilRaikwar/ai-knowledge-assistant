from app.rag.loader import load_document


def test_txt_is_one_page_and_form_feed_splits_pages() -> None:
    pages = load_document("notes.txt", b"\xef\xbb\xbfHello\nworld")
    assert pages == [(1, "Hello\nworld")]

    paged = load_document("notes.txt", b"First page\fSecond page")
    assert paged == [(1, "First page"), (2, "Second page")]


def test_pdf_text_extraction() -> None:
    text = "Annual leave is 22 working days."
    pages = load_document("policy.pdf", _simple_pdf(text))
    assert len(pages) == 1
    assert pages[0][0] == 1
    assert "Annual leave is 22 working days" in pages[0][1]


def test_rejects_other_extensions() -> None:
    try:
        load_document("notes.md", b"hello")
    except ValueError as exc:
        assert "PDF" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def _simple_pdf(text: str) -> bytes:
    """A one-page PDF that pypdf can extract, without an extra PDF library."""
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode()
    output += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        output += f"{offset:010d} 00000 n \n".encode()
    output += (
        f"trailer<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return bytes(output)
