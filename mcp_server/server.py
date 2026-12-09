"""MCP server exposing task and clock tools.

Run over stdio (default), which the API process can spawn itself:

    python -m mcp_server.server

Or over streamable HTTP for a separate container:

    MCP_TRANSPORT=http MCP_HOST=0.0.0.0 MCP_PORT=8001 python -m mcp_server.server

The task database path comes from TASKS_DB_PATH and is read on each call.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.fastmcp import FastMCP

from mcp_server.leave_store import LeaveStore
from mcp_server.tasks_db import TaskStore

_INSTRUCTIONS = (
    "Tools for the AI Knowledge Assistant. Create and list tasks, read the current "
    "date and time, and file leave requests. Leave is two steps: preview_leave_request "
    "does not write a request; confirm_leave_request files it. The caller's role comes "
    "from the server, not from the model. Task due dates and leave dates are YYYY-MM-DD."
)


def _db_path() -> str:
    return os.environ.get("TASKS_DB_PATH", "data/tasks.db")


def _store() -> TaskStore:
    return TaskStore(_db_path())


def _leave_store() -> LeaveStore:
    raw = os.environ.get("LEAVE_CONFIRM_TTL_SECONDS", "900") or "900"
    try:
        ttl = int(raw)
    except ValueError:
        ttl = 900
    if ttl < 1:
        ttl = 900
    return LeaveStore(_db_path(), ttl_seconds=ttl)


def _actor() -> tuple[str, str]:
    role = os.environ.get("MCP_ACTOR_ROLE", "employee").strip().lower()
    if role not in {"employee", "manager", "admin"}:
        role = "employee"
    actor = os.environ.get("MCP_ACTOR_ID", "demo-employee").strip() or "demo-employee"
    return actor, role


def build_server() -> FastMCP:
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    host = os.environ.get("MCP_HOST", "0.0.0.0" if transport == "http" else "127.0.0.1")
    port = int(os.environ.get("MCP_PORT", "8001"))
    log_level = os.environ.get("MCP_LOG_LEVEL", "WARNING")
    server = FastMCP(
        "knowledge-assistant-tools",
        instructions=_INSTRUCTIONS,
        host=host,
        port=port,
        log_level=log_level,  # type: ignore[arg-type]
        stateless_http=True,
        json_response=True,
    )

    @server.tool()
    def create_task(
        title: str,
        due_date: str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a task and store it.

        title: short name of the task.
        due_date: absolute date in YYYY-MM-DD format, if the user gave a deadline.
        description: optional extra detail.
        """
        task = _store().create_task(title=title, description=description, due_date=due_date)
        return {"status": "created", **task}

    @server.tool()
    def get_current_datetime(timezone: str = "Asia/Kolkata") -> dict[str, Any]:
        """Return the current date and time in the requested IANA timezone.

        timezone defaults to Asia/Kolkata. Use this before creating a task when
        the user says today, tomorrow, or another relative date.
        """
        try:
            zone = ZoneInfo(timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown timezone: {timezone}") from exc
        now = datetime.now(zone)
        return {
            "timezone": timezone,
            "iso": now.isoformat(timespec="seconds"),
            "date": now.date().isoformat(),
            "time": now.strftime("%H:%M:%S"),
            "human": now.strftime("%A, %d %B %Y, %I:%M %p %Z"),
        }

    @server.tool()
    def list_tasks() -> dict[str, Any]:
        """List tasks that have been created, newest first."""
        tasks = _store().list_tasks()
        return {"tasks": tasks, "count": len(tasks)}

    @server.tool()
    def preview_leave_request(
        start_date: str,
        end_date: str,
        reason: str,
        employee_id: str | None = None,
    ) -> dict[str, Any]:
        """Prepare a leave request and return a one-time confirmation token.

        This does not file the request. File it only by calling confirm_leave_request
        with the pending id and the token the user repeats back. Dates are YYYY-MM-DD.
        An employee may only preview a request for their own id.
        """
        actor, role = _actor()
        return _leave_store().preview(
            actor=actor,
            role=role,
            employee_id=employee_id,
            start_date=start_date,
            end_date=end_date,
            reason=reason,
        )

    @server.tool()
    def confirm_leave_request(pending_id: str, confirmation_token: str) -> dict[str, Any]:
        """File a leave request that was previewed. The token is single-use."""
        actor, role = _actor()
        return _leave_store().confirm(
            actor=actor,
            role=role,
            pending_id=pending_id,
            confirmation_token=confirmation_token,
        )

    @server.tool()
    def decide_leave_request(request_id: int, decision: str) -> dict[str, Any]:
        """Approve or reject a submitted leave request. Managers and admins only.

        decision is "approve" or "reject". The server role is not a tool argument.
        """
        actor, role = _actor()
        return _leave_store().decide(actor=actor, role=role, request_id=request_id, decision=decision)

    @server.tool()
    def cancel_leave_request(request_id: int) -> dict[str, Any]:
        """Cancel a submitted leave request. The owner or an admin may cancel it."""
        actor, role = _actor()
        return _leave_store().cancel(actor=actor, role=role, request_id=request_id)

    @server.tool()
    def list_leave_requests() -> dict[str, Any]:
        """List leave requests. Employees see their own. Managers and admins see all."""
        actor, role = _actor()
        return _leave_store().list_requests(actor=actor, role=role)

    @server.tool()
    def list_audit_log(limit: int = 20) -> dict[str, Any]:
        """Read the tool audit log. Admins only. Denied reads are themselves audited."""
        actor, role = _actor()
        return _leave_store().list_audit(actor=actor, role=role, limit=limit)

    return server


def main() -> None:
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    server = build_server()
    if transport == "http":
        server.run(transport="streamable-http")
        return
    if transport != "stdio":
        raise SystemExit(f"Unsupported MCP_TRANSPORT: {transport}")
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
