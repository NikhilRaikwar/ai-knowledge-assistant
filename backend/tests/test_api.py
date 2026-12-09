"""API coverage for upload, grounded answers, and the two MCP tools.

The LLM is the heuristic fallback and embeddings are lexical, so this file
passes with no API key and no model download. The MCP server is a real
stdio subprocess.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings, repo_root
from app.constants import NOT_FOUND_MESSAGE
from app.factory import create_app

ROOT = repo_root()


@pytest.fixture
def app(tmp_path: Path):
    settings = Settings(
        llm_mode="heuristic",
        openrouter_api_key="",
        embeddings_provider="lexical",
        chroma_path=str(tmp_path / "chroma"),
        tasks_db_path=str(tmp_path / "tasks.db"),
        mcp_transport="stdio",
        relevance_threshold=0.2,
    )
    return create_app(settings)


def _client(app):
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_health_and_empty_lists(app) -> None:
    async with _client(app) as client:
        health = await client.get("/health")
        documents = await client.get("/documents")
        tasks = await client.get("/tasks")

    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["llm_mode"] == "heuristic"
    assert body["vector_store"] == "chromadb"
    assert body["mcp_transport"] == "stdio"
    assert body["documents"] == 0
    assert documents.json() == {"documents": []}
    assert tasks.json() == {"tasks": []}


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_and_empty_files(app) -> None:
    async with _client(app) as client:
        rejected = await client.post("/upload", files={"file": ("notes.md", b"hello", "text/markdown")})
        empty = await client.post("/upload", files={"file": ("empty.txt", b"", "text/plain")})
        blank = await client.post("/chat", json={"message": "   "})

    assert rejected.status_code == 400
    assert empty.status_code == 400
    assert blank.status_code == 422


@pytest.mark.asyncio
async def test_three_demo_scenarios(app) -> None:
    sample = (ROOT / "samples" / "hr_policy.txt").read_bytes()
    async with _client(app) as client:
        uploaded = await client.post(
            "/upload",
            files={"file": ("hr_policy.txt", sample, "text/plain")},
        )
        again = await client.post(
            "/upload",
            files={"file": ("hr_policy.txt", sample, "text/plain")},
        )
        documents = await client.get("/documents")
        answer = await client.post(
            "/chat",
            json={"message": "What is our company's annual leave policy?"},
        )
        missing = await client.post(
            "/chat",
            json={"message": "What is the sabbatical policy for astronauts?"},
        )
        created = await client.post(
            "/chat",
            json={"message": "Create a task to review the annual leave policy tomorrow."},
        )
        clock = await client.post(
            "/chat",
            json={"message": "What is the current date and time?"},
        )
        tasks = await client.get("/tasks")

    assert uploaded.status_code == 200
    assert uploaded.json()["chunk_count"] >= 2
    assert again.status_code == 200
    assert documents.json()["documents"][0]["filename"] == "hr_policy.txt"
    assert len(documents.json()["documents"]) == 1

    policy = answer.json()
    assert policy["route"] == "rag"
    assert "22" in policy["answer"]
    assert "[hr_policy.txt, page " in policy["answer"]
    assert policy["sources"]
    assert policy["sources"][0]["filename"] == "hr_policy.txt"
    assert policy["tool_calls"] == []
    assert policy["trace"]["tokens_estimated"] is True
    assert policy["trace"]["estimated_cost_usd"] is None
    assert policy["trace"]["latency_ms"] >= 0
    assert any(span["name"] == "retrieve" for span in policy["trace"]["spans"])
    assert any(span["name"] == "llm" for span in policy["trace"]["spans"])

    assert missing.json()["answer"] == NOT_FOUND_MESSAGE
    assert missing.json()["sources"] == []

    task_body = created.json()
    assert task_body["route"] == "tool"
    names = [call["name"] for call in task_body["tool_calls"]]
    assert names.index("get_current_datetime") < names.index("create_task")
    clock_result = next(call["result"] for call in task_body["tool_calls"] if call["name"] == "get_current_datetime")
    task_call = next(call for call in task_body["tool_calls"] if call["name"] == "create_task")
    expected_due = (date.fromisoformat(clock_result["date"]) + timedelta(days=1)).isoformat()
    assert task_call["args"]["title"] == "Review the annual leave policy"
    assert task_call["args"]["due_date"] == expected_due
    assert task_call["result"]["status"] == "created"
    assert f"#{task_call['result']['id']}" in task_body["answer"]
    assert expected_due in task_body["answer"]

    clock_body = clock.json()
    assert clock_body["route"] == "tool"
    assert clock_body["tool_calls"][0]["name"] == "get_current_datetime"
    assert "Asia/Kolkata" in clock_body["answer"]
    assert clock_body["tool_calls"][0]["result"]["iso"] in clock_body["answer"]

    stored = tasks.json()["tasks"]
    assert len(stored) == 1
    assert stored[0]["title"] == "Review the annual leave policy"
    assert stored[0]["due_date"] == expected_due
