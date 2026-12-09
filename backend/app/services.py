"""Wire settings into the objects the API and the agent share."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.agent.graph import build_graph
from app.agent.mcp_client import MCPClient
from app.config import Settings
from app.llm import LLM, build_llm
from app.rag.embeddings import Embeddings, build_embeddings
from app.rag.retriever import Retriever
from app.rag.vectorstore import ChromaVectorStore, VectorStore


@dataclass
class AppServices:
    settings: Settings
    llm_mode: str
    embeddings: Embeddings
    store: VectorStore
    retriever: Retriever
    llm: LLM
    mcp: MCPClient
    graph: object


def build_services(settings: Settings) -> AppServices:
    Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)
    Path(settings.tasks_db_path).parent.mkdir(parents=True, exist_ok=True)
    embeddings = build_embeddings(settings.embeddings_provider, settings.embedding_model)
    store = ChromaVectorStore(settings.chroma_path)
    retriever = Retriever(
        embeddings,
        store,
        k=settings.top_k,
        threshold=settings.relevance_threshold,
        mode=settings.retrieval_mode,
        candidate_k=settings.candidate_k,
        rerank_k=settings.rerank_k,
        rrf_k=settings.rrf_k,
        bm25_k1=settings.bm25_k1,
        bm25_b=settings.bm25_b,
        df_fraction=settings.bm25_rescue_df_fraction,
        reranker_name=settings.reranker,
        reranker_model=settings.colbert_model,
    )
    llm = build_llm(settings)
    mcp = MCPClient(settings)
    graph = build_graph(llm, retriever, mcp)
    return AppServices(
        settings=settings,
        llm_mode=settings.resolved_llm_mode,
        embeddings=embeddings,
        store=store,
        retriever=retriever,
        llm=llm,
        mcp=mcp,
        graph=graph,
    )
