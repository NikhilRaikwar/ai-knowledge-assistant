"""Leave requests: confirmation, role checks, audit log, and the agent guard."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.agent.graph import build_graph
from app.agent.mcp_client import ToolSpec
from app.llm import HeuristicLLM
from mcp_server.leave_store import LeaveStore

ROOT = Path(__file__).resolve().parents[2]


class StubRetriever:
    def retrieve(self, query: str) -> list:
        return []


class FakeMCP:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def connect(self):
        return self

    async def list_tools(self, session: object) -> list[ToolSpec]:
        return [
            ToolSpec(name="preview_leave_request", description="", input_schema={"type": "object"}),
            ToolSpec(name="confirm_leave_request", description="", input_schema={"type": "object"}),
        ]

    async def call_tool(self, session: object, name: str, arguments: dict):
        self.calls.append((name, arguments))
        if name == "preview_leave_request":
            return {
                "status": "pending_confirmation",
                "pending_id": "abcd1234",
                "confirmation_token": "super-secret-token",
                "preview": arguments,
            }
        return {"status": "submitted", "id": 1, "employee_id": "demo-employee", "start_date": "2026-12-20", "end_date": "2026-12-22"}


def test_preview_does_not_file_and_token_is_not_stored(tmp_path: Path) -> None:
    store = LeaveStore(str(tmp_path / "tasks.db"), ttl_seconds=60)
    pending = store.preview(
        actor="demo-employee",
        role="employee",
        employee_id=None,
        start_date="2026-12-20",
        end_date="2026-12-22",
        reason="Family travel over the holiday",
    )
    assert pending["status"] == "pending_confirmation"
    assert store.list_requests(actor="demo-employee", role="employee")["count"] == 0
    raw = (tmp_path / "tasks.db").read_bytes()
    assert pending["confirmation_token"].encode() not in raw

    filed = store.confirm(
        actor="demo-employee",
        role="employee",
        pending_id=pending["pending_id"],
        confirmation_token=pending["confirmation_token"],
    )
    assert filed["status"] == "submitted"
    assert filed["days"] == 3
    with pytest.raises(ValueError, match="does not match"):
        store.confirm(
            actor="demo-employee",
            role="employee",
            pending_id=pending["pending_id"],
            confirmation_token=pending["confirmation_token"],
        )


def test_employee_cannot_file_for_someone_else_or_approve(tmp_path: Path) -> None:
    store = LeaveStore(str(tmp_path / "tasks.db"))
    with pytest.raises(ValueError, match="your own"):
        store.preview(
            actor="demo-employee",
            role="employee",
            employee_id="someone-else",
            start_date="2026-12-20",
            end_date="2026-12-20",
            reason="This should be refused",
        )
    pending = store.preview(
        actor="demo-employee",
        role="employee",
        employee_id="demo-employee",
        start_date="2026-12-20",
        end_date="2026-12-21",
        reason="Medical appointment tomorrow",
    )
    filed = store.confirm(
        actor="demo-employee",
        role="employee",
        pending_id=pending["pending_id"],
        confirmation_token=pending["confirmation_token"],
    )
    with pytest.raises(ValueError, match="Only a manager"):
        store.decide(actor="demo-employee", role="employee", request_id=filed["id"], decision="approve")
    with pytest.raises(ValueError, match="Only an admin"):
        store.list_audit(actor="demo-employee", role="employee")
    decided = store.decide(actor="mgr-1", role="manager", request_id=filed["id"], decision="approve")
    assert decided["status"] == "approved"
    audit = store.list_audit(actor="root", role="admin", limit=20)
    outcomes = [(entry["tool"], entry["outcome"]) for entry in audit["entries"]]
    assert ("preview_leave_request", "denied") in outcomes
    assert ("decide_leave_request", "denied") in outcomes
    assert ("decide_leave_request", "committed") in outcomes
    assert ("list_audit_log", "denied") in outcomes


def test_expired_token_is_refused(tmp_path: Path) -> None:
    now = {"at": datetime(2026, 12, 1, tzinfo=timezone.utc)}
    store = LeaveStore(str(tmp_path / "tasks.db"), ttl_seconds=60, clock=lambda: now["at"])
    pending = store.preview(
        actor="demo-employee",
        role="employee",
        employee_id=None,
        start_date="2026-12-20",
        end_date="2026-12-20",
        reason="Need one day for a move",
    )
    now["at"] = now["at"] + timedelta(minutes=5)
    with pytest.raises(ValueError, match="does not match"):
        store.confirm(
            actor="demo-employee",
            role="employee",
            pending_id=pending["pending_id"],
            confirmation_token=pending["confirmation_token"],
        )
    assert store.list_requests(actor="demo-employee", role="employee")["count"] == 0


def test_span_limit_and_bad_dates(tmp_path: Path) -> None:
    store = LeaveStore(str(tmp_path / "tasks.db"))
    with pytest.raises(ValueError, match="30 days"):
        store.preview(
            actor="demo-employee",
            role="employee",
            employee_id=None,
            start_date="2026-01-01",
            end_date="2026-03-01",
            reason="This span is far too long",
        )
    with pytest.raises(ValueError, match="valid date"):
        store.preview(
            actor="demo-employee",
            role="employee",
            employee_id=None,
            start_date="tomorrow",
            end_date="2026-12-02",
            reason="Relative dates are not accepted",
        )


@pytest.mark.asyncio
async def test_agent_previews_and_refuses_to_auto_confirm() -> None:
    mcp = FakeMCP()
    graph = build_graph(HeuristicLLM(), StubRetriever(), mcp)
    preview = await graph.ainvoke({
        "query": "Please file a leave request from 2026-12-20 to 2026-12-22 because I am moving house.",
    })
    assert preview["route"] == "tool"
    assert [call["name"] for call in preview["tool_calls"]] == ["preview_leave_request"]
    assert "not filed" in preview["answer"].lower() or "have not filed" in preview["answer"].lower()
    assert mcp.calls[0][0] == "preview_leave_request"
    assert mcp.calls[0][1]["start_date"] == "2026-12-20"

    eager = FakeMCP()
    scripted_graph = build_graph(_ScriptedConfirm(), StubRetriever(), eager)
    refused = await scripted_graph.ainvoke({"query": "File the leave request now."})
    assert eager.calls == []
    assert refused["tool_calls"][0]["result"]["status"] == "confirmation_required"
    assert refused["tool_calls"][0]["args"]["confirmation_token"] == "***"

    allowed = FakeMCP()
    allowed_graph = build_graph(_ScriptedConfirm(), StubRetriever(), allowed)
    filed = await allowed_graph.ainvoke({
        "query": "confirm pending id abcd1234 token super-secret-token",
    })
    assert allowed.calls[0][0] == "confirm_leave_request"
    assert allowed.calls[0][1]["confirmation_token"] == "super-secret-token"
    assert "Filed leave request #1" in filed["answer"]


class _ScriptedConfirm:
    def complete(self, *, purpose: str, system: str, user: str) -> str:
        if purpose == "route":
            return json.dumps({"route": "tool", "reason": "leave"})
        return json.dumps({
            "action": "call_tool",
            "tool": "confirm_leave_request",
            "arguments": {"pending_id": "abcd1234", "confirmation_token": "super-secret-token"},
        })


@pytest.mark.asyncio
async def test_mcp_leave_tools_over_stdio(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["TASKS_DB_PATH"] = str(tmp_path / "tasks.db")
    env["MCP_TRANSPORT"] = "stdio"
    env["MCP_ACTOR_ID"] = "demo-employee"
    env["MCP_ACTOR_ROLE"] = "employee"
    env["MCP_LOG_LEVEL"] = "WARNING"
    params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_server.server"], cwd=str(ROOT), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            preview = await session.call_tool(
                "preview_leave_request",
                {
                    "start_date": "2026-12-20",
                    "end_date": "2026-12-22",
                    "reason": "Travel to see family",
                },
            )
            assert preview.isError is False
            body = preview.structuredContent
            assert body is not None
            assert body["status"] == "pending_confirmation"
            denied = await session.call_tool(
                "decide_leave_request",
                {"request_id": 1, "decision": "approve"},
            )
            assert denied.isError is True
            confirmed = await session.call_tool(
                "confirm_leave_request",
                {"pending_id": body["pending_id"], "confirmation_token": body["confirmation_token"]},
            )
            assert confirmed.isError is False
            assert confirmed.structuredContent["status"] == "submitted"
