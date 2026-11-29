"""LangGraph workflow: router, then documents, a tool, or a direct reply.

The router is an explicit node. It returns {"route", "reason"} and the graph
branches. Document answers are grounded in retrieved chunks. Tool calls go
through the MCP client, which discovers the tool list at runtime.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date, timedelta
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.agent.mcp_client import MCPClient, ToolSpec
from app.agent.prompts import DIRECT_SYSTEM, RAG_SYSTEM, ROUTER_SYSTEM, tool_system
from app.constants import NOT_FOUND_MESSAGE
from app.llm import LLM, parse_json_object
from app.rag.models import RetrievedChunk
from app.rag.retriever import Retriever

logger = logging.getLogger(__name__)

MAX_TOOL_STEPS = 4
_RELATIVE_DATE = re.compile(r"\b(today|tomorrow|yesterday|tonight|next week|next month)\b", re.IGNORECASE)
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class AgentState(TypedDict, total=False):
    query: str
    route: str
    reason: str
    answer: str
    sources: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]


def build_graph(llm: LLM, retriever: Retriever, mcp: MCPClient):
    async def router(state: AgentState) -> dict[str, Any]:
        raw = llm.complete(purpose="route", system=ROUTER_SYSTEM, user=state["query"])
        try:
            data = parse_json_object(raw)
            route = str(data.get("route", "")).lower().strip()
            reason = str(data.get("reason") or "").strip()
        except ValueError:
            route = "rag"
            reason = "The router reply was not valid JSON, so I searched your documents."
        if route not in {"rag", "tool", "direct"}:
            reason = reason or f"Unrecognized route, so I searched your documents."
            route = "rag"
        if not reason:
            reason = "Routed by the assistant."
        logger.info("route=%s reason=%s", route, reason)
        return {"route": route, "reason": reason}

    async def rag_node(state: AgentState) -> dict[str, Any]:
        hits = await asyncio.to_thread(retriever.retrieve, state["query"])
        if not hits:
            return {"answer": NOT_FOUND_MESSAGE, "sources": [], "tool_calls": []}
        answer = llm.complete(
            purpose="rag",
            system=RAG_SYSTEM,
            user=f"Question:\n{state['query']}\n\nContext:\n{_format_context(hits)}",
        ).strip()
        if not answer:
            answer = NOT_FOUND_MESSAGE
        sources = [
            {
                "filename": hit.filename,
                "page": hit.page,
                "snippet": _snippet(hit.text, state["query"]),
            }
            for hit in hits
        ]
        return {"answer": answer, "sources": sources, "tool_calls": []}

    async def tool_node(state: AgentState) -> dict[str, Any]:
        query = state["query"]
        try:
            async with mcp.connect() as session:
                tools = await mcp.list_tools(session)
                calls: list[dict[str, Any]] = []
                if _query_has_relative_date(query) and _has_tool(tools, "get_current_datetime"):
                    result = await mcp.call_tool(
                        session,
                        "get_current_datetime",
                        {"timezone": "Asia/Kolkata"},
                    )
                    calls.append(
                        {
                            "name": "get_current_datetime",
                            "args": {"timezone": "Asia/Kolkata"},
                            "result": result,
                        }
                    )
                answer: str | None = None
                for _step in range(MAX_TOOL_STEPS):
                    raw = llm.complete(
                        purpose="tool",
                        system=tool_system(tools),
                        user=_tool_user(query, calls),
                    )
                    try:
                        decision = parse_json_object(raw)
                    except ValueError:
                        continue
                    action = str(decision.get("action") or "")
                    if action == "final":
                        answer = str(decision.get("answer") or "").strip() or "Done."
                        break
                    if action != "call_tool":
                        continue
                    name = str(decision.get("tool") or "")
                    args = decision.get("arguments")
                    if args is None:
                        args = decision.get("args") or {}
                    if not isinstance(args, dict):
                        args = {}
                    if not _has_tool(tools, name):
                        calls.append(
                            {
                                "name": name,
                                "args": args,
                                "result": {"error": "That tool is not available."},
                            }
                        )
                        continue
                    if name == "create_task":
                        args = _absolute_due_date(query, args, calls)
                    try:
                        result = await mcp.call_tool(session, name, args)
                    except Exception as exc:
                        result = {"error": str(exc)}
                    calls.append({"name": name, "args": args, "result": result})
                if answer is None:
                    answer = _fallback_tool_answer(calls)
                return {"answer": answer, "tool_calls": calls, "sources": []}
        except Exception as exc:
            logger.exception("MCP session failed")
            return {
                "answer": f"I couldn't reach the tools service. {exc}",
                "tool_calls": [],
                "sources": [],
            }

    async def direct_node(state: AgentState) -> dict[str, Any]:
        answer = llm.complete(purpose="direct", system=DIRECT_SYSTEM, user=state["query"]).strip()
        return {"answer": answer or "Hello.", "sources": [], "tool_calls": []}

    async def responder(state: AgentState) -> dict[str, Any]:
        answer = (state.get("answer") or "").strip() or "I wasn't able to produce an answer."
        sources = list(state.get("sources") or [])
        if state.get("route") == "rag" and sources and "[" not in answer and answer != NOT_FOUND_MESSAGE:
            cites = ", ".join(f"[{item['filename']}, page {item['page']}]" for item in sources[:4])
            answer = f"{answer}\n\nSources: {cites}"
        return {
            "answer": answer,
            "sources": sources,
            "tool_calls": list(state.get("tool_calls") or []),
            "route": state.get("route") or "direct",
            "reason": state.get("reason") or "",
        }

    graph = StateGraph(AgentState)
    graph.add_node("router", router)
    graph.add_node("rag", rag_node)
    graph.add_node("tool", tool_node)
    graph.add_node("direct", direct_node)
    graph.add_node("responder", responder)
    graph.set_entry_point("router")
    graph.add_conditional_edges(
        "router",
        lambda state: state.get("route", "rag"),
        {"rag": "rag", "tool": "tool", "direct": "direct"},
    )
    graph.add_edge("rag", "responder")
    graph.add_edge("tool", "responder")
    graph.add_edge("direct", "responder")
    graph.add_edge("responder", END)
    return graph.compile()


def _format_context(hits: list[RetrievedChunk]) -> str:
    blocks = [f"[{hit.filename}, page {hit.page}]\n{hit.text}" for hit in hits]
    return "\n\n".join(blocks)


def _snippet(text: str, query: str = "", limit: int = 280) -> str:
    """Quote the part of the chunk that mentions the question, not the overlap tail."""
    compact = " ".join(text.split())
    start = 0
    lowered = compact.lower()
    for term in re.findall(r"[a-z0-9]{4,}", query.lower()):
        index = lowered.find(term)
        if index != -1:
            start = max(0, index - 40)
            break
    excerpt = compact[start : start + limit].strip()
    if start > 0:
        excerpt = "…" + excerpt
    if start + limit < len(compact):
        excerpt = excerpt.rstrip() + "…"
    return excerpt


def _has_tool(tools: list[ToolSpec], name: str) -> bool:
    return any(tool.name == name for tool in tools)


def _query_has_relative_date(query: str) -> bool:
    return _RELATIVE_DATE.search(query) is not None


def _tool_user(query: str, calls: list[dict[str, Any]]) -> str:
    lines = [f"User request:\n{query}", "Tool results so far:"]
    if not calls:
        lines.append("none")
    for call in calls:
        lines.append(
            "TOOL {name} ARGS {args} RESULT {result}".format(
                name=call["name"],
                args=json.dumps(call["args"], ensure_ascii=False),
                result=json.dumps(call["result"], ensure_ascii=False),
            )
        )
    return "\n".join(lines)


def _absolute_due_date(query: str, args: dict[str, Any], calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Rewrite a relative due date using a date the clock tool already returned."""
    due = args.get("due_date")
    if isinstance(due, str) and _ISO_DATE.fullmatch(due.strip()):
        return args
    resolved = _date_from_calls(calls)
    if resolved is None:
        return args
    text = f"{query} {due or ''}".lower()
    updated = dict(args)
    if "tomorrow" in text:
        updated["due_date"] = (resolved + timedelta(days=1)).isoformat()
    elif "yesterday" in text:
        updated["due_date"] = (resolved - timedelta(days=1)).isoformat()
    elif "next week" in text:
        updated["due_date"] = (resolved + timedelta(days=7)).isoformat()
    elif "today" in text or "tonight" in text:
        updated["due_date"] = resolved.isoformat()
    return updated


def _date_from_calls(calls: list[dict[str, Any]]) -> date | None:
    for call in calls:
        if call.get("name") != "get_current_datetime":
            continue
        result = call.get("result") or {}
        if not isinstance(result, dict):
            continue
        raw = str(result.get("date") or str(result.get("iso", ""))[:10])
        if _ISO_DATE.fullmatch(raw):
            return date.fromisoformat(raw)
    return None


def _fallback_tool_answer(calls: list[dict[str, Any]]) -> str:
    if not calls:
        return "I couldn't complete that tool request."
    last = calls[-1]
    return f"I ran {last['name']}. Result: {json.dumps(last['result'], ensure_ascii=False)}"
