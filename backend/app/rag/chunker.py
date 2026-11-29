"""Split extracted pages into overlapping chunks that keep filename and page."""

from __future__ import annotations

from app.rag.models import Chunk


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    filename: str,
    doc_id: str,
    size: int = 800,
    overlap: int = 120,
) -> list[Chunk]:
    """Chunk each page separately so a citation always names the source page.

    Cuts prefer a paragraph or sentence boundary in the last half of the window.
    The next window starts `overlap` characters before the cut.
    """
    if size <= 0:
        raise ValueError("chunk size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be >= 0 and smaller than size")

    chunks: list[Chunk] = []
    for page_number, text in pages:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if not normalized:
            continue
        start = 0
        length = len(normalized)
        while start < length:
            end = _cut(normalized, start, size)
            piece = normalized[start:end].strip()
            if piece:
                chunks.append(
                    Chunk(
                        text=piece,
                        filename=filename,
                        page=page_number,
                        chunk_index=len(chunks),
                        doc_id=doc_id,
                    )
                )
            if end >= length:
                break
            next_start = end - overlap
            if next_start <= start:
                next_start = start + 1
            start = next_start
    return chunks


def _cut(text: str, start: int, size: int) -> int:
    hard_end = min(start + size, len(text))
    if hard_end >= len(text):
        return len(text)
    window = text[start:hard_end]
    minimum = int(size * 0.5)
    for separator in ("\n\n", "\n", ". ", " "):
        index = window.rfind(separator)
        if index >= minimum:
            return start + index + len(separator)
    return hard_end
