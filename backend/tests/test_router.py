"""Router and tool selection with a mocked LLM. No network and no API key."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

import pytest

from app.agent.graph import build_graph
from app.agent.mcp_client import ToolSpec
from app.constants import NOT_FOUND_MESSAGE
from app.llm import HeuristicLLM
from app.rag.models import RetrievedChunk


class ScriptedLLM:
    def __init__(self, scripts: dict[str, list[str]]) -> None:
        self.scripts = scripts
        self.calls: list[tuple[str, str, str]] = []

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        self.calls.append((purpose, system, user))
        queue = self.scripts.get(purpose)
        if not queue:
            raise AssertionError(f"no scripted response for {purpose}")
        return queue.pop(0)


class StubRetriever:
    def __init__(self, hits: list[RetrievedChunk]) -> None:
        self.hits = hits

    def retrieve(self, query: str) -> list[RetrievedChunk]:
        return self.hits


class FakeMCP:
    def __init__(self, tools: list[ToolSpec], results: dict[str, Any]) -> None:
        self.tools = tools
        self.results = results
        self.calls: list[tuple[str, dict]] = []
        self.listings = 0

    @asynccontextmanager
    async def connect(self):
        yield self

    async def list_tools(self, session: object) -> list[ToolSpec]:
        self.listings += 1
        return self.tools

    async def call_tool(self, session: object, name: str, arguments: dict) -> Any:
        self.calls.append((name, arguments))
        if name not in self.results:
            raise RuntimeError(f"unexpected tool {name}")
        value = self.results[name]
        return value(arguments) if callable(value) else value


def _clock() -> dict[str, str]:
    return {
        "timezone": "Asia/Kolkata",
        "iso": "2026-11-29T22:00:00+05:30",
        "date": "2026-11-29",
        "time": "22:00:00",
        "human": "Sunday, 29 November 2026, 10:00 PM IST",
    }


@pytest.mark.asyncio
async def test_router_sends_document_questions_to_rag() -> None:
    llm = ScriptedLLM(
        {
            "route": [json.dumps({"route": "rag", "reason": "policy question"})],
            "rag": ["Employees receive 22 working days. [hr_policy.txt, page 1]"],
        }
    )
    retriever = StubRetriever(
        [
            RetrievedChunk(
                text="Employees receive 22 working days of annual leave.",
                filename="hr_policy.txt",
                page=1,
                score=0.8,
                chunk_index=0,
            )
        ]
    )
    graph = build_graph(llm, retriever, FakeMCP([], {}))
    result = await graph.ainvoke({"query": "What is our company's annual leave policy?"})

    assert result["route"] == "rag"
    assert result["reason"] == "policy question"
    assert result["sources"][0]["filename"] == "hr_policy.txt"
    assert result["sources"][0]["page"] == 1
    assert "22 working days" in result["answer"]
    assert "[hr_policy.txt, page 1]" in result["answer"]


@pytest.mark.asyncio
async def test_router_says_not_found_without_calling_the_model_when_nothing_matches() -> None:
    llm = ScriptedLLM({"route": [json.dumps({"route": "rag", "reason": "might be in the docs"})]})
    graph = build_graph(llm, StubRetriever([]), FakeMCP([], {}))
    result = await graph.ainvoke({"query": "What is the sabbatical policy?"})

    assert result["answer"] == NOT_FOUND_MESSAGE
    assert result["sources"] == []
    assert "rag" not in llm.scripts


@pytest.mark.asyncio
async def test_invalid_router_json_falls_back_to_documents() -> None:
    llm = ScriptedLLM({"route": ["sorry, not json"]})
    graph = build_graph(llm, StubRetriever([]), FakeMCP([], {}))
    result = await graph.ainvoke({"query": "Tell me about leave"})

    assert result["route"] == "rag"
    assert result["answer"] == NOT_FOUND_MESSAGE


@pytest.mark.asyncio
async def test_tool_choice_uses_discovered_tools_not_a_fixed_list() -> None:
    llm = ScriptedLLM(
        {
            "route": [json.dumps({"route": "tool", "reason": "custom tool"})],
            "tool": [
                json.dumps({"action": "call_tool", "tool": "echo_magic", "arguments": {"text": "hi"}}),
                json.dumps({"action": "final", "answer": "echoed hi"}),
            ],
        }
    )
    mcp = FakeMCP(
        tools=[
            ToolSpec(
                name="echo_magic",
                description="Echo text back",
                input_schema={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
            )
        ],
        results={"echo_magic": lambda args: {"echo": args["text"]}},
    )
    graph = build_graph(llm, StubRetriever([]), mcp)
    result = await graph.ainvoke({"query": "Please echo hi"})

    assert mcp.listings == 1
    assert mcp.calls == [("echo_magic", {"text": "hi"})]
    assert result["tool_calls"][0]["result"] == {"echo": "hi"}
    assert result["answer"] == "echoed hi"
    tool_systems = [system for purpose, system, _user in llm.calls if purpose == "tool"]
    assert tool_systems
    catalog = tool_systems[0].split("Discovered tools:", 1)[1].split("Return a single JSON", 1)[0]
    assert "echo_magic" in catalog
    assert "create_task" not in catalog


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("model_title", "expected_title"),
    [
        ("Review the annual leave policy", "Review the annual leave policy"),
        ("Review annual leave policy", "Review the annual leave policy"),
        ("Review leave rules", "Review leave rules"),
    ],
)
async def test_relative_date_calls_the_clock_tool_before_creating_a_task(model_title: str, expected_title: str) -> None:
    llm = ScriptedLLM(
        {
            "route": [json.dumps({"route": "tool", "reason": "create a task"})],
            "tool": [
                json.dumps(
                    {
                        "action": "call_tool",
                        "tool": "create_task",
                        "arguments": {"title": model_title, "due_date": "tomorrow"},
                    }
                ),
                json.dumps({"action": "final", "answer": "Created task #7 due 2026-11-30."}),
            ],
        }
    )
    mcp = FakeMCP(
        tools=[
            ToolSpec(name="get_current_datetime", description="clock", input_schema={"type": "object"}),
            ToolSpec(name="create_task", description="tasks", input_schema={"type": "object"}),
        ],
        results={
            "get_current_datetime": _clock(),
            "create_task": lambda args: {
                "status": "created",
                "id": 7,
                "title": args["title"],
                "description": None,
                "due_date": args.get("due_date"),
                "created_at": "2026-11-29T22:00:00+05:30",
            },
        },
    )
    graph = build_graph(llm, StubRetriever([]), mcp)
    result = await graph.ainvoke({"query": "Create a task to review the annual leave policy tomorrow."})

    assert [name for name, _args in mcp.calls] == ["get_current_datetime", "create_task"]
    assert mcp.calls[1][1]["title"] == expected_title
    assert mcp.calls[1][1]["due_date"] == "2026-11-30"
    assert result["tool_calls"][1]["result"]["title"] == expected_title
    assert result["tool_calls"][1]["args"]["due_date"] == "2026-11-30"


@pytest.mark.asyncio
async def test_direct_route_skips_documents_and_tools() -> None:
    llm = ScriptedLLM(
        {
            "route": [json.dumps({"route": "direct", "reason": "greeting"})],
            "direct": ["Hello. I can search documents and create tasks."],
        }
    )
    mcp = FakeMCP(tools=[], results={})
    graph = build_graph(llm, StubRetriever([]), mcp)
    result = await graph.ainvoke({"query": "Hello"})

    assert result["route"] == "direct"
    assert result["answer"].startswith("Hello")
    assert result["sources"] == []
    assert result["tool_calls"] == []
    assert mcp.listings == 0


@pytest.mark.asyncio
async def test_unavailable_tool_is_not_reported_as_an_execution() -> None:
    llm = ScriptedLLM(
        {
            "route": [json.dumps({"route": "tool", "reason": "requested an unsupported tool"})],
            "tool": [json.dumps({"action": "call_tool", "tool": "unavailable", "arguments": {}})],
        }
    )
    mcp = FakeMCP([], {})
    result = await build_graph(llm, StubRetriever([]), mcp).ainvoke({"query": "Run a tool"})
    assert "unavailable" in result["answer"]
    assert result["tool_calls"] == []
    assert mcp.calls == []

@pytest.mark.parametrize(
    ("question", "route"),
    [
        ("What time does annual leave need to be requested?", "rag"),
        ("What day does the leave policy start?", "rag"),
        ("What is the current date and time?", "tool"),
        ("What is the current time?", "tool"),
        ("What time is it?", "tool"),
        ("What is today's date?", "tool"),
        ("What day is it today?", "tool"),
    ],
)
def test_heuristic_clock_route_requires_current_time_intent(question, route):
    result = HeuristicLLM().complete(purpose="route", system="", user=question)
    assert json.loads(result)["route"] == route


@pytest.mark.asyncio
async def test_model_can_call_clock_then_create_task():
    llm = ScriptedLLM({
        "route": [json.dumps({"route": "tool", "reason": "create a task"})],
        "tool": [
            json.dumps({"action": "call_tool", "tool": "get_current_datetime", "arguments": {}}),
            json.dumps({"action": "call_tool", "tool": "create_task", "arguments": {
                "title": "Review the annual leave policy", "due_date": "2026-11-30",
            }}),
        ],
    })
    mcp = FakeMCP(
        tools=[
            ToolSpec(name=name, description="", input_schema={"type": "object"})
            for name in ("get_current_datetime", "create_task")
        ],
        results={
            "get_current_datetime": _clock(),
            "create_task": lambda args: {"status": "created", "id": 7, **args},
        },
    )
    result = await build_graph(llm, StubRetriever([]), mcp).ainvoke({
        "query": "Check the current date, then create a task to review the annual leave policy.",
    })
    assert [name for name, _ in mcp.calls] == ["get_current_datetime", "create_task"]
    assert result["tool_calls"][-1]["result"]["status"] == "created"
    assert "Created task #7" in result["answer"]
