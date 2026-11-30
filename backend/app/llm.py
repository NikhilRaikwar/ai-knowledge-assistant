"""LLM client.

OpenRouter speaks the OpenAI chat API. When no key is configured, HeuristicLLM
follows the same purpose contracts (route, rag, tool, direct) with deterministic
rules so the three demo scenarios and the test suite run without a network call.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Protocol

from app.constants import NOT_FOUND_MESSAGE

DEFAULT_OPENROUTER_MODEL = "liquid/lfm-3-1.7b:free"


class CompletionError(RuntimeError):
    """Fixed, user-facing provider error. Never includes upstream request data."""

    def __init__(self, message: str, status: int = 502) -> None:
        super().__init__(message)
        self.status = status


_JSON_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_TOKEN = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an the of and or to for in on at by from with as is are was were be it this that we our you your what which who how when where why do does did not our us".split()
)


class LLM(Protocol):
    def complete(self, *, purpose: str, system: str, user: str) -> str:
        """Return the model text for one of: route, rag, tool, direct."""


def parse_json_object(text: str) -> dict:
    """Parse a JSON object, tolerating a markdown fence around it."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = _JSON_FENCE.sub("", cleaned).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match is None:
            raise ValueError("response did not contain a JSON object") from None
        data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("response JSON was not an object")
    return data


class OpenRouterLLM:
    def __init__(self, *, api_key: str, model: str, base_url: str) -> None:
        from openai import OpenAI

        self.model = model
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=35,
            max_retries=0,
            default_headers={
                "HTTP-Referer": "https://github.com/ai-knowledge-assistant",
                "X-Title": "AI Knowledge Assistant",
            },
        ) if api_key else None

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        if self.client is None:
            raise CompletionError("OpenRouter isn’t configured. Add the server API key and restart the backend.", 503)
        kwargs: dict = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 1800,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if purpose in {"route", "tool"}:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            response = self.client.chat.completions.create(**kwargs)
        except APITimeoutError:
            raise CompletionError("OpenRouter took too long to respond. Try again shortly.", 504) from None
        except APIConnectionError:
            raise CompletionError("The backend couldn’t connect to OpenRouter.") from None
        except APIStatusError as exc:
            status = exc.status_code
            if status in {401, 403}:
                raise CompletionError("OpenRouter rejected the credentials or access to this model. Check the server configuration.") from None
            if status == 402:
                raise CompletionError("OpenRouter requires credits for this request. Check that the configured model is free.") from None
            if status in {404, 410, 503}:
                raise CompletionError("The configured OpenRouter model is unavailable. Try again or change the server model.", 503) from None
            if status == 429:
                raise CompletionError("OpenRouter rate limit reached. Wait before trying again.", 429) from None
            if status == 400:
                raise CompletionError("OpenRouter rejected the request. Check that the model supports the requested response format.") from None
            raise CompletionError("OpenRouter couldn’t complete the request.") from None
        content = response.choices[0].message.content if response.choices else None
        if not isinstance(content, str) or not content.strip():
            raise CompletionError("OpenRouter returned an empty or unreadable response.")
        return content


class HeuristicLLM:
    """Keyword stand-in used when OPENROUTER_API_KEY is empty."""

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        if purpose == "route":
            return json.dumps(_route(user))
        if purpose == "tool":
            return json.dumps(_tool_action(system, user))
        if purpose == "rag":
            return _grounded_answer(user)
        if purpose == "direct":
            return _direct_answer(user)
        raise ValueError(f"unknown purpose: {purpose}")


def _route(user: str) -> dict[str, str]:
    query = user.lower()
    if re.search(r"\b(create|add|make)\b.{0,40}\btask\b", query) or "remind me" in query:
        return {"route": "tool", "reason": "The user wants a task to be created."}
    if re.search(r"\b(list|show|get)\b.{0,20}\btasks?\b", query) or "my tasks" in query:
        return {"route": "tool", "reason": "The user wants the task list."}
    if re.search(r"\b(current date|current time|date and time|what time|what day)\b", query) or (
        re.search(r"\b(date|time)\b", query) and not re.search(r"\b(policy|leave|handbook|document)\b", query)
    ):
        return {"route": "tool", "reason": "The user is asking for the current date or time."}
    if re.search(r"^(hi|hello|hey|thanks|thank you)\b", query) or "who are you" in query or "what can you do" in query:
        return {"route": "direct", "reason": "General conversation, no documents or tools needed."}
    return {"route": "rag", "reason": "The question should be answered from uploaded documents."}


def _tool_names(system: str) -> set[str]:
    return set(re.findall(r'"name"\s*:\s*"([^"]+)"', system))


def _tool_results(user: str) -> list[tuple[str, dict, dict]]:
    found: list[tuple[str, dict, dict]] = []
    for match in re.finditer(r"^TOOL (\S+) ARGS (.*) RESULT (.*)$", user, re.MULTILINE):
        found.append((match.group(1), json.loads(match.group(2)), json.loads(match.group(3))))
    return found


def _request_line(user: str) -> str:
    match = re.search(r"User request:\n(.+)", user)
    return match.group(1).strip() if match else user.strip()


def _tool_action(system: str, user: str) -> dict:
    names = _tool_names(system)
    request = _request_line(user).lower()
    done = {name for name, _args, _result in _tool_results(user)}

    if re.search(r"\b(create|add|make)\b.{0,40}\btask\b", request) or "remind me" in request:
        if "create_task" in names and "create_task" not in done:
            return {
                "action": "call_tool",
                "tool": "create_task",
                "arguments": _task_arguments(user),
            }
        if "create_task" in done:
            return {"action": "final", "answer": _confirm_task(user)}

    if re.search(r"\b(list|show|get)\b.{0,20}\btasks?\b", request) or "my tasks" in request:
        if "list_tasks" in names and "list_tasks" not in done:
            return {"action": "call_tool", "tool": "list_tasks", "arguments": {}}
        return {"action": "final", "answer": _confirm_list(user)}

    if "get_current_datetime" in names and "get_current_datetime" not in done:
        return {
            "action": "call_tool",
            "tool": "get_current_datetime",
            "arguments": {"timezone": "Asia/Kolkata"},
        }
    if "get_current_datetime" in done:
        return {"action": "final", "answer": _confirm_clock(user)}
    return {
        "action": "final",
        "answer": "I can search your documents, create a task, list tasks, or tell you the current date and time.",
    }


def _task_arguments(user: str) -> dict[str, str]:
    request = _request_line(user)
    title = re.sub(r"(?i)^please\s+", "", request).strip()
    title = re.sub(r"(?i)^(create|add|make)\s+(a\s+)?(new\s+)?task\s+(to\s+|for\s+)?", "", title).strip()
    title = re.sub(r"(?i)\s+\b(tomorrow|today|yesterday|tonight|next week|next month)\b\.?$", "", title).strip()
    explicit = re.search(r"(?i)\s+(?:(?:due\s+)?(?:on|by)\s+|due\s+)(\d{4}-\d{2}-\d{2})\.?$", title)
    if explicit:
        title = title[:explicit.start()]
    title = title.rstrip(".").strip() or "New task"
    title = title[0].upper() + title[1:]
    arguments: dict[str, str] = {"title": title}
    due = explicit.group(1) if explicit else _due_date(user, request.lower())
    if due:
        arguments["due_date"] = due
    return arguments


def _due_date(user: str, request: str) -> str | None:
    base = _clock_date(user)
    if base is None:
        return None
    if "tomorrow" in request:
        return (base + timedelta(days=1)).isoformat()
    if "yesterday" in request:
        return (base - timedelta(days=1)).isoformat()
    if "next week" in request:
        return (base + timedelta(days=7)).isoformat()
    if "today" in request or "tonight" in request:
        return base.isoformat()
    return None


def _clock_date(user: str) -> date | None:
    for name, _args, result in _tool_results(user):
        if name != "get_current_datetime":
            continue
        raw = result.get("date") or str(result.get("iso", ""))[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(raw)):
            return date.fromisoformat(str(raw))
    return None


def _confirm_task(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "create_task" and "id" in result:
            due = result.get("due_date")
            due_text = f" It is due on {due}." if due else ""
            return f"Created task #{result['id']}: {result.get('title')}.{due_text}"
    return "I tried to create the task, but the tool did not return an id."


def _confirm_clock(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "get_current_datetime" and result.get("human"):
            return (
                f"The current date and time ({result.get('timezone', 'Asia/Kolkata')}) "
                f"is {result['human']} ({result.get('iso')})."
            )
    return "I could not read the current date and time."


def _confirm_list(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "list_tasks":
            tasks = result.get("tasks") or []
            if not tasks:
                return "There are no tasks yet."
            lines = [f"#{task['id']} {task['title']}" + (f" (due {task['due_date']})" if task.get("due_date") else "") for task in tasks]
            return "Here are your tasks:\n" + "\n".join(lines)
    return "I could not list the tasks."


def _grounded_answer(user: str) -> str:
    question, _, context = user.partition("Context:\n")
    blocks = _context_blocks(context)
    if not blocks:
        return NOT_FOUND_MESSAGE
    question_tokens = _tokens(question)
    best_score = -1
    best: tuple[str, int, str] | None = None
    for filename, page, body in blocks:
        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", body) if part.strip()]
        for index, sentence in enumerate(sentences):
            score = len(_tokens(sentence) & question_tokens)
            if score > best_score:
                best_score = score
                follow = f" {sentences[index + 1]}" if index + 1 < len(sentences) else ""
                best = (filename, page, f"{sentence}{follow}")
    if best is None or best_score <= 0:
        return NOT_FOUND_MESSAGE
    filename, page, excerpt = best
    return f"According to [{filename}, page {page}], {excerpt}"


def _context_blocks(context: str) -> list[tuple[str, int, str]]:
    blocks: list[tuple[str, int, str]] = []
    for part in re.split(r"\n\n(?=\[)", context.strip()):
        header, _, body = part.partition("\n")
        match = re.match(r"\[(.+), page (\d+)\]", header.strip())
        if match and body.strip():
            blocks.append((match.group(1), int(match.group(2)), body.strip()))
    return blocks


def _tokens(text: str) -> set[str]:
    return {token for token in _TOKEN.findall(text.lower()) if token not in _STOPWORDS and len(token) > 2}


def _direct_answer(user: str) -> str:
    query = user.lower()
    if "what can you do" in query or "who are you" in query:
        return (
            "I'm the AI Knowledge Assistant. I answer questions from documents you upload, "
            "create and list tasks, and tell you the current date and time."
        )
    return "Hello. Ask me about a document you uploaded, or tell me to create a task."


def build_llm(settings: object) -> LLM:
    """Build the client selected by settings.resolved_llm_mode."""
    mode = settings.resolved_llm_mode  # type: ignore[attr-defined]
    if mode == "heuristic":
        return HeuristicLLM()
    if mode == "openrouter":
        key = settings.openrouter_api_key.strip()  # type: ignore[attr-defined]
        return OpenRouterLLM(
            api_key=key,
            model=settings.openrouter_model,  # type: ignore[attr-defined]
            base_url=settings.openrouter_base_url,  # type: ignore[attr-defined]
        )
    raise RuntimeError(f"Unknown LLM mode: {mode}")
