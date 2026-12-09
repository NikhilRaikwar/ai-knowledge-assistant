"""Upload, chat, document list, task list, and health."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, UploadFile

from app.api.schemas import (
    ChatRequest,
    ChatResponse,
    DocumentList,
    DocumentOut,
    HealthResponse,
    TaskList,
    TaskOut,
)
from app.rag.indexer import index_document
from app.llm import CompletionError
from app.services import AppServices
from app.trace import request_trace

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _services(request: Request) -> AppServices:
    return request.app.state.services


@router.get("/")
def root() -> dict[str, str]:
    return {
        "name": "AI Knowledge Assistant",
        "health": "/health",
        "docs": "/docs",
    }


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    services = _services(request)
    settings = services.settings
    try:
        documents = len(services.store.list_documents())
    except Exception:
        logger.exception("health could not list documents")
        documents = 0
    return HealthResponse(
        status="ok",
        llm_mode=services.llm_mode,
        model=settings.openrouter_model if services.llm_mode == "openrouter" else "heuristic",
        embeddings=settings.embeddings_provider,
        embedding_model=settings.embedding_model if settings.embeddings_provider == "fastembed" else "lexical-hash",
        vector_store="chromadb",
        mcp_transport=settings.mcp_transport,
        retrieval_mode=settings.retrieval_mode,
        reranker=settings.reranker,
        documents=documents,
    )


@router.get("/documents", response_model=DocumentList)
def documents(request: Request) -> DocumentList:
    rows = _services(request).store.list_documents()
    return DocumentList(documents=[DocumentOut(**row) for row in rows])


@router.post("/upload", response_model=DocumentOut)
async def upload(file: UploadFile, request: Request) -> DocumentOut:
    if not file.filename:
        raise HTTPException(status_code=400, detail="A filename is required")
    filename = Path(file.filename).name
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".txt"}:
        raise HTTPException(status_code=400, detail="Only PDF and TXT files are supported")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 10 MB")
    services = _services(request)
    try:
        summary = await asyncio.to_thread(
            index_document,
            filename=filename,
            data=data,
            embeddings=services.embeddings,
            store=services.store,
            chunk_size=services.settings.chunk_size,
            chunk_overlap=services.settings.chunk_overlap,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DocumentOut(**summary)  # type: ignore[arg-type]


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    services = _services(request)
    started = time.perf_counter()
    try:
        with request_trace() as trace:
            try:
                result = await services.graph.ainvoke({"query": body.message})
            finally:
                trace.request_latency_ms = (time.perf_counter() - started) * 1000
            payload = trace.to_dict()
    except CompletionError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    except Exception:
        logger.error("Unexpected error handling a chat request")
        raise HTTPException(status_code=502, detail="The Assistant couldn’t complete the request.") from None
    route = result.get("route") or "direct"
    if route not in {"rag", "tool", "direct"}:
        route = "direct"
    tool_calls = result.get("tool_calls") or []
    logger.info(
        "chat completed",
        extra={
            "folio": {
                "route": route,
                "latency_ms": payload.get("latency_ms"),
                "prompt_tokens": payload.get("prompt_tokens"),
                "completion_tokens": payload.get("completion_tokens"),
                "tokens_estimated": payload.get("tokens_estimated"),
                "estimated_cost_usd": payload.get("estimated_cost_usd"),
                "tools": [call.get("name") for call in tool_calls if isinstance(call, dict)],
            }
        },
    )
    return ChatResponse(
        answer=result.get("answer") or "",
        route=route,
        reason=result.get("reason") or "",
        sources=result.get("sources") or [],
        tool_calls=tool_calls,
        trace=payload,
    )


@router.get("/tasks", response_model=TaskList)
async def tasks(request: Request) -> TaskList:
    services = _services(request)
    try:
        async with services.mcp.connect() as session:
            result = await services.mcp.call_tool(session, "list_tasks", {})
    except Exception:
        logger.error("Could not list tasks through MCP")
        raise HTTPException(status_code=502, detail="Could not reach the tools service.") from None
    rows = result.get("tasks", []) if isinstance(result, dict) else []
    return TaskList(tasks=[TaskOut(**row) for row in rows])
