"""MCP tool behaviour: SQLite task storage and a real stdio MCP session."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_server.tasks_db import TaskStore

ROOT = Path(__file__).resolve().parents[2]


def test_task_store_create_and_list(tmp_path: Path) -> None:
    store = TaskStore(str(tmp_path / "tasks.db"))
    created = store.create_task(
        title="  Review the handbook  ",
        description="  Read section 3  ",
        due_date="2026-11-30",
    )
    assert created["id"] == 1
    assert created["title"] == "Review the handbook"
    assert created["description"] == "Read section 3"
    assert created["due_date"] == "2026-11-30"
    assert created["created_at"].startswith(datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d"))

    second = store.create_task(title="File expenses")
    listed = store.list_tasks()
    assert [item["id"] for item in listed] == [second["id"], created["id"]]
    assert listed[0]["description"] is None


def test_task_store_rejects_blank_title(tmp_path: Path) -> None:
    store = TaskStore(str(tmp_path / "tasks.db"))
    with pytest.raises(ValueError, match="title"):
        store.create_task(title="   ")


@pytest.mark.parametrize("due_date", ["tomorrow", "2026-02-30", "20261130", "2026-W49-1"])
def test_task_store_rejects_invalid_due_dates(tmp_path: Path, due_date: str) -> None:
    store = TaskStore(str(tmp_path / "tasks.db"))
    with pytest.raises(ValueError, match="valid date"):
        store.create_task(title="Review the policy", due_date=due_date)
    assert store.list_tasks() == []


@pytest.mark.asyncio
async def test_mcp_stdio_discovers_and_calls_tools(tmp_path: Path) -> None:
    db_path = tmp_path / "tasks.db"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["TASKS_DB_PATH"] = str(db_path)
    env["MCP_TRANSPORT"] = "stdio"
    env["MCP_LOG_LEVEL"] = "WARNING"
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(ROOT),
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = {tool.name for tool in listed.tools}
            assert names == {
                "create_task",
                "get_current_datetime",
                "list_tasks",
                "preview_leave_request",
                "confirm_leave_request",
                "decide_leave_request",
                "cancel_leave_request",
                "list_leave_requests",
                "list_audit_log",
            }

            clock = await session.call_tool(
                "get_current_datetime",
                {"timezone": "Asia/Kolkata"},
            )
            assert clock.isError is False
            payload = clock.structuredContent
            assert payload is not None
            assert payload["timezone"] == "Asia/Kolkata"
            assert "T" in payload["iso"]
            assert payload["date"]
            assert payload["human"]

            bad_zone = await session.call_tool(
                "get_current_datetime",
                {"timezone": "Not/AZone"},
            )
            assert bad_zone.isError is True

            created = await session.call_tool(
                "create_task",
                {
                    "title": "Review the annual leave policy",
                    "due_date": "2026-12-01",
                    "description": "Check the handbook",
                },
            )
            assert created.isError is False
            task = created.structuredContent
            assert task is not None
            assert task["status"] == "created"
            assert task["title"] == "Review the annual leave policy"
            assert task["due_date"] == "2026-12-01"
            assert task["id"] == 1

            invalid = await session.call_tool(
                "create_task", {"title": "Invalid date", "due_date": "2026-02-31"},
            )
            assert invalid.isError is True

            listed_tasks = await session.call_tool("list_tasks", {})
            assert listed_tasks.isError is False
            body = listed_tasks.structuredContent
            assert body is not None
            assert body["count"] == 1
            assert body["tasks"][0]["id"] == 1
