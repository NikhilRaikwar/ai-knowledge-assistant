"""MCP client. Tools are discovered with list_tools; nothing is hardcoded here.

stdio is the default. The API process spawns the server as a child, so one
container (or one local command) is enough and there is no extra port to keep
alive. That is the reliable shape for a single Render web service.

Streamable HTTP is available for a separate MCP process, which is what
docker-compose uses. The call path is the same: open a session, list tools,
call a tool by the name the server returned.
"""

from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

from app.config import Settings, repo_root


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


class MCPClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.repo_root = repo_root()

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[ClientSession]:
        if self.settings.mcp_transport == "http":
            async with streamablehttp_client(self.settings.mcp_http_url) as (read, write, _session_id):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session
            return

        env = os.environ.copy()
        env.pop("OPENROUTER_API_KEY", None)
        env["PYTHONPATH"] = str(self.repo_root) + os.pathsep + env.get("PYTHONPATH", "")
        env["TASKS_DB_PATH"] = self.settings.tasks_db_path
        env["MCP_TRANSPORT"] = "stdio"
        env["MCP_LOG_LEVEL"] = env.get("MCP_LOG_LEVEL", "WARNING")
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
            cwd=str(self.repo_root),
            env=env,
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session

    async def list_tools(self, session: ClientSession) -> list[ToolSpec]:
        result = await session.list_tools()
        return [
            ToolSpec(
                name=tool.name,
                description=tool.description or "",
                input_schema=dict(tool.inputSchema or {"type": "object", "properties": {}}),
            )
            for tool in result.tools
        ]

    async def call_tool(self, session: ClientSession, name: str, arguments: dict[str, Any]) -> Any:
        result = await session.call_tool(name, arguments)
        if result.isError:
            message = _content_text(result) or "tool call failed"
            raise RuntimeError(message)
        if result.structuredContent is not None:
            return result.structuredContent
        text = _content_text(result)
        if not text:
            return {}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}


def _content_text(result: Any) -> str:
    parts: list[str] = []
    for block in result.content or []:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts).strip()
