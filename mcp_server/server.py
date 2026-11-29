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

from mcp_server.tasks_db import TaskStore

_INSTRUCTIONS = (
    "Tools for the AI Knowledge Assistant. Create and list tasks, and read the "
    "current date and time. Task due dates should be absolute dates (YYYY-MM-DD)."
)


def _store() -> TaskStore:
    return TaskStore(os.environ.get("TASKS_DB_PATH", "data/tasks.db"))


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
