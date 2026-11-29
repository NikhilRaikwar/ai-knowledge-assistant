"""Turn an uploaded file into stored chunks."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.rag.chunker import chunk_pages
from app.rag.embeddings import Embeddings
from app.rag.loader import load_document
from app.rag.models import VectorRecord
from app.rag.vectorstore import VectorStore


def index_document(
    *,
    filename: str,
    data: bytes,
    embeddings: Embeddings,
    store: VectorStore,
    chunk_size: int,
    chunk_overlap: int,
) -> dict[str, object]:
    pages = load_document(filename, data)
    doc_id = str(uuid4())
    chunks = chunk_pages(
        pages,
        filename=filename,
        doc_id=doc_id,
        size=chunk_size,
        overlap=chunk_overlap,
    )
    if not chunks:
        raise ValueError("Document has no extractable text")

    uploaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    store.delete_by_filename(filename)
    vectors = embeddings.embed_documents([chunk.text for chunk in chunks])
    records = [
        VectorRecord(
            id=f"{doc_id}:{chunk.chunk_index}",
            text=chunk.text,
            embedding=vector,
            metadata={
                "doc_id": doc_id,
                "filename": filename,
                "page": chunk.page,
                "chunk_index": chunk.chunk_index,
                "uploaded_at": uploaded_at,
            },
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    store.add(records)
    return {
        "id": doc_id,
        "filename": filename,
        "chunk_count": len(chunks),
        "uploaded_at": uploaded_at,
    }
