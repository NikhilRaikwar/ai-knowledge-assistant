"""FastAPI application factory. Importing this module does not load an embedding model."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings
from app.api.routes import router
from app.services import build_services


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="AI Knowledge Assistant",
        version="1.0.0",
        summary="Upload documents, ask questions with RAG, and run MCP tools.",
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
