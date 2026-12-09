"""LangGraph workflow: router, then documents, a tool, or a direct reply.

The router is an explicit node. It returns {"route", "reason"} and the graph
branches. Document answers are grounded in retrieved chunks. Tool calls go
through the MCP client, which discovers the tool list at runtime.
"""

from __future__ import annotations

import asyncio
import calendar
import json
import logging
import re
from datetime import date, timedelta
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from app.agent.mcp_client import MCPClient, ToolSpec
from app.agent.prompts import DIRECT_SYSTEM, RAG_SYSTEM, ROUTER_SYSTEM, tool_system
from app.constants import NOT_FOUND_MESSAGE
from app.llm import CompletionError, LLM, OpenRouterLLM, parse_json_object
from app.rag.models import RetrievedChunk
from app.rag.retriever import Retriever

logger = logging.getLogger(__name__)

MAX_TOOL_STEPS = 4
_RELATIVE_DATE = re.compile(r"\b(today|tomorrow|yesterday|tonight|next week|next month)\b", re.IGNORECASE)
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_RELATIVE_TASK_REQUEST = re.compile(
    rf"(?:please\s+)?(?:create|add|make)\s+(?:a\s+)?(?:new\s+)?task\s+to\s+(?P<title>.+?)\s+{_RELATIVE_DATE.pattern}[.?!]?",
    re.IGNORECASE,
)


class AgentState(TypedDict, total=False):
    query: str
    route: str
    reason: str
    answer: str
    sources: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]


def build_graph(llm: LLM, retriever: Retriever, mcp: MCPClient):
    strict = isinstance(llm, OpenRouterLLM)

    async def complete(purpose: str, system: str, user: str) -> str:
        return await asyncio.to_thread(llm.complete, purpose=purpose, system=system, user=user)

    async def router(state: AgentState) -> dict[str, Any]:
        raw = await complete("route", ROUTER_SYSTEM, state["query"])
        try:
            data = parse_json_object(raw)
            route = str(data.get("route", "")).lower().strip()
            reason = str(data.get("reason") or "").strip()
        except ValueError:
            if strict:
                raise CompletionError("OpenRouter returned invalid routing data. Try rephrasing your request.") from None
            route = "rag"
            reason = "The router reply was not valid JSON, so I searched your documents."
        if route not in {"rag", "tool", "direct"}:
            if strict:
                raise CompletionError("OpenRouter selected an unrecognized route. Try rephrasing your request.")
            reason = reason or f"Unrecognized route, so I searched your documents."
            route = "rag"
        if not reason:
            reason = "Routed by the assistant."
        logger.info("route=%s", route)
        return {"route": route, "reason": reason}

    async def rag_node(state: AgentState) -> dict[str, Any]:
        hits = await asyncio.to_thread(retriever.retrieve, state["query"])
        if not hits:
            return {"answer": NOT_FOUND_MESSAGE, "sources": [], "tool_calls": []}
        answer = (await complete(
            "rag", RAG_SYSTEM, f"Question:\n{state['query']}\n\nContext:\n{_format_context(hits)}",
        )).strip()
        if not answer:
            answer = NOT_FOUND_MESSAGE
        if answer == NOT_FOUND_MESSAGE:
            return {"answer": answer, "sources": [], "tool_calls": []}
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
                    clock_args = {"timezone": "Asia/Kolkata"}
                    try:
                        result = await mcp.call_tool(session, "get_current_datetime", clock_args)
                    except Exception as exc:
                        return {
                            "answer": "The clock tool couldn’t resolve the requested date.",
                            "tool_calls": [{"name": "get_current_datetime", "args": clock_args, "result": {"error": _tool_error(exc)}}],
                            "sources": [],
                        }
                    calls.append(
                        {
                            "name": "get_current_datetime",
                            "args": clock_args,
                            "result": result,
                        }
                    )
                answer: str | None = None
                for _step in range(MAX_TOOL_STEPS):
                    raw = await complete("tool", tool_system(tools), _tool_user(query, calls))
                    try:
                        decision = parse_json_object(raw)
                    except ValueError:
                        if strict:
                            raise CompletionError("OpenRouter returned invalid tool instructions. Try rephrasing your request.") from None
                        continue
                    action = str(decision.get("action") or "")
                    if action == "final":
                        if strict and not isinstance(decision.get("answer"), str):
                            raise CompletionError("OpenRouter returned an unreadable tool reply.")
                        answer = str(decision.get("answer") or "").strip() if calls else "No tool was run. Try asking for a specific task or the current time."
                        break
                    if action != "call_tool":
                        if strict:
                            raise CompletionError("OpenRouter returned an unsupported tool instruction.")
                        continue
                    name = str(decision.get("tool") or "")
                    args = decision.get("arguments")
                    if args is None:
                        args = decision.get("args") or {}
                    if not isinstance(args, dict):
                        if strict:
                            raise CompletionError("OpenRouter returned invalid tool arguments.")
                        args = {}
                    if not _has_tool(tools, name):
                        answer = "The requested tool is unavailable."
                        break
                    if name == "create_task":
                        args = _absolute_due_date(query, args, calls)
                        args = _preserve_task_title(query, args)
                        if _query_has_relative_date(query) and _date_from_calls(calls) is None:
                            answer = "The clock didn’t return a date. The task was not created."
                            break
                    if name == "confirm_leave_request" and not _user_repeated_confirmation(query, args):
                        result = {
                            "error": "Refused to confirm. The user must supply the pending id and confirmation token.",
                            "status": "confirmation_required",
                        }
                        calls.append({"name": name, "args": _redact_token(args), "result": result})
                        answer = "I will not file that leave request until you send the pending id and confirmation token."
                        break
                    try:
                        result = await mcp.call_tool(session, name, args)
                    except Exception as exc:
                        result = {"error": _tool_error(exc)}
                    calls.append({"name": name, "args": _redact_token(args), "result": result})
                    if isinstance(result, dict) and "error" in result:
                        answer = "The tool couldn’t complete the request."
                        break
                    if name == "preview_leave_request" and result.get("status") == "pending_confirmation":
                        answer = (
                            "I have not filed this leave request. "
                            f"Reply with pending id {result.get('pending_id')} and confirmation token "
                            f"{result.get('confirmation_token')} to file it."
                        )
                        break
                    if name == "confirm_leave_request" and result.get("status") == "submitted":
                        answer = (
                            f"Filed leave request #{result.get('id')} for {result.get('employee_id')} "
                            f"({result.get('start_date')} to {result.get('end_date')})."
                        )
                        break
                    # A saved task needs no second model decision. This protects
                    # against duplicate writes and provider errors after the insert.
                    if name == "create_task" and isinstance(result, dict) and result.get("status") == "created":
                        due = f" It is due on {result['due_date']}." if result.get("due_date") else ""
                        answer = f"Created task #{result['id']}: {result['title']}.{due}"
                        break
                if calls and calls[-1]["name"] == "get_current_datetime":
                    clock = calls[-1]["result"]
                    if isinstance(clock, dict) and clock.get("human") and clock.get("iso"):
                        answer = f"The current date and time ({clock.get('timezone')}) is {clock['human']} ({clock['iso']})."
                if answer is None:
                    answer = _fallback_tool_answer(calls)
                return {"answer": answer, "tool_calls": calls, "sources": []}
        except CompletionError:
            raise
        except Exception:
            logger.error("MCP session failed")
            return {
                "answer": "I couldn't reach the tools service. Check that the backend can start or connect to MCP.",
                "tool_calls": [],
                "sources": [],
            }

    async def direct_node(state: AgentState) -> dict[str, Any]:
        answer = (await complete("direct", DIRECT_SYSTEM, state["query"])).strip()
        return {"answer": answer or "Hello.", "sources": [], "tool_calls": []}

    async def responder(state: AgentState) -> dict[str, Any]:
        answer = (state.get("answer") or "").strip() or "I wasn't able to produce an answer."
        sources = list(state.get("sources") or [])
        if state.get("route") == "rag" and sources and answer != NOT_FOUND_MESSAGE:
            citations = list(dict.fromkeys(f"[{item['filename']}, page {item['page']}]" for item in sources))
            answer = re.sub(r"\[[^\[\]\n]+, page \d+\]", lambda match: match[0] if match[0] in citations else "", answer)
            if not any(citation in answer for citation in citations):
                answer = f"{answer.rstrip()}\n\nSources: {', '.join(citations[:4])}"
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
    elif "next month" in text:
        year, month = divmod(resolved.year * 12 + resolved.month, 12)
        updated["due_date"] = date(year, month + 1, min(resolved.day, calendar.monthrange(year, month + 1)[1])).isoformat()
    elif "today" in text or "tonight" in text:
        updated["due_date"] = resolved.isoformat()
    return updated


def _preserve_task_title(query: str, args: dict[str, Any]) -> dict[str, Any]:
    """Keep the user's wording when the model only changes articles or formatting."""
    match = _RELATIVE_TASK_REQUEST.fullmatch(query.strip())
    title = args.get("title")
    if match is None or not isinstance(title, str):
        return args

    requested = match["title"].strip()
    articles = {"a", "an", "the"}
    requested_words = [word for word in re.findall(r"\w+", requested.casefold()) if word not in articles]
    model_words = [word for word in re.findall(r"\w+", title.casefold()) if word not in articles]
    if requested_words and requested_words == model_words:
        return {**args, "title": requested[0].upper() + requested[1:]}
    return args


def _tool_error(exc: Exception) -> str:
    message = " ".join(str(exc).split())
    for known in ("due_date must be a valid date in YYYY-MM-DD format", "title is required", "Unknown timezone"):
        if known in message:
            return "Choose a valid IANA timezone, such as Asia/Kolkata." if known == "Unknown timezone" else known
    if _safe_tool_message(message):
        return message
    return "The tools service could not complete this action."


def _safe_tool_message(message: str) -> bool:
    if not message or len(message) > 300:
        return False
    lowered = message.lower()
    blocked = ("traceback", "exception", "api key", "secret", "token_hash", "sqlite")
    return not any(word in lowered for word in blocked)


def _user_repeated_confirmation(query: str, args: dict[str, Any]) -> bool:
    """The model may only confirm a token the user actually typed."""
    pending = str(args.get("pending_id") or "").strip()
    token = str(args.get("confirmation_token") or "").strip()
    if len(pending) < 4 or len(token) < 8:
        return False
    return pending in query and token in query


def _redact_token(args: dict[str, Any]) -> dict[str, Any]:
    if "confirmation_token" not in args:
        return args
    updated = dict(args)
    updated["confirmation_token"] = "***" if str(updated.get("confirmation_token") or "") else ""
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
