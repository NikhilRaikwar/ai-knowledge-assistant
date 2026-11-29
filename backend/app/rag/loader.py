"""Extract text pages from PDF and TXT uploads."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader


def load_document(filename: str, data: bytes) -> list[tuple[int, str]]:
    """Return (page_number, text) pairs. Page numbers start at 1.

    TXT files are a single page unless they contain form-feed characters.
    """
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return _load_pdf(data)
    if suffix == ".txt":
        return _load_text(data)
    raise ValueError("Only PDF and TXT files are supported")


def _load_pdf(data: bytes) -> list[tuple[int, str]]:
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise ValueError("Could not read that PDF") from exc
    pages: list[tuple[int, str]] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        cleaned = text.strip()
        if cleaned:
            pages.append((index, cleaned))
    return pages


def _load_text(data: bytes) -> list[tuple[int, str]]:
    text = data.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    parts = text.split("\f")
    pages: list[tuple[int, str]] = []
    for index, part in enumerate(parts, start=1):
        cleaned = part.strip()
        if cleaned:
            pages.append((index, cleaned))
    return pages
