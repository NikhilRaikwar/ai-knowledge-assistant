"""FastAPI application factory. Importing this module does not load an embedding model."""

from __future__ import annotations

from contextlib import asynccontextmanager
from asyncio import to_thread

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings
from app.api.routes import router
from app.services import build_services


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.embeddings_provider == "fastembed":
            await to_thread(app.state.services.embeddings.embed_query, "Startup warm-up")
        yield

    app = FastAPI(
        title="AI Knowledge Assistant",
        version="1.0.0",
        summary="Upload documents, ask questions with RAG, and run MCP tools.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.services = build_services(settings)
    app.include_router(router)
    return app
