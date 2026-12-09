"""LLM client.

OpenRouter speaks the OpenAI chat API. When no key is configured, HeuristicLLM
follows the same purpose contracts (route, rag, tool, direct) with deterministic
rules so the three demo scenarios and the test suite run without a network call.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

from app.constants import NOT_FOUND_MESSAGE
from app.trace import current_trace

logger = logging.getLogger(__name__)

DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"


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
        """Return the model text for one of: route, rag, tool, direct, judge."""


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int | None
    completion_tokens: int | None
    estimated: bool


_RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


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


class OpenAICompatibleLLM:
    """Chat Completions client. OpenRouter and OpenAI differ by base URL and key."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        label: str,
        timeout: float = 35.0,
        max_retries: int = 2,
        backoff_seconds: float = 0.25,
    ) -> None:
        from openai import OpenAI

        self.model = model
        self.label = label
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.last_usage: Usage | None = None
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=0,
            default_headers={
                "HTTP-Referer": "https://github.com/NikhilRaikwar/ai-knowledge-assistant",
                "X-Title": "Folio",
            },
        ) if api_key else None

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        if self.client is None:
            raise CompletionError(
                f"{self.label} isn’t configured. Add the server API key and restart the backend.",
                503,
            )
        kwargs: dict = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 1800,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if purpose in {"route", "tool", "judge"}:
            kwargs["response_format"] = {"type": "json_object"}

        def call() -> object:
            return self.client.chat.completions.create(**kwargs)

        attempt = 0
        while True:
            try:
                response = call()
                break
            except APITimeoutError:
                if attempt >= self.max_retries:
                    raise CompletionError(f"{self.label} took too long to respond. Try again shortly.", 504) from None
            except APIConnectionError:
                if attempt >= self.max_retries:
                    raise CompletionError(f"The backend couldn’t connect to {self.label}.") from None
            except APIStatusError as exc:
                mapped = _map_status(self.label, exc.status_code)
                if exc.status_code not in _RETRYABLE_STATUS or attempt >= self.max_retries:
                    raise mapped from None
            if self.backoff_seconds:
                time.sleep(self.backoff_seconds * (2 ** attempt))
            attempt += 1
        content = response.choices[0].message.content if response.choices else None
        if not isinstance(content, str) or not content.strip():
            raise CompletionError(f"{self.label} returned an empty or unreadable response.")
        usage = getattr(response, "usage", None)
        self.last_usage = Usage(
            _as_int(getattr(usage, "prompt_tokens", None) if usage else None)
            or _as_int(getattr(usage, "input_tokens", None) if usage else None),
            _as_int(getattr(usage, "completion_tokens", None) if usage else None)
            or _as_int(getattr(usage, "output_tokens", None) if usage else None),
            False,
        )
        return content


class OpenRouterLLM(OpenAICompatibleLLM):
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout: float = 35.0,
        max_retries: int = 2,
        backoff_seconds: float = 0.25,
    ) -> None:
        super().__init__(
            api_key=api_key,
            model=model,
            base_url=base_url,
            label="OpenRouter",
            timeout=timeout,
            max_retries=max_retries,
            backoff_seconds=backoff_seconds,
        )


class AnthropicLLM:
    """Anthropic Messages API via httpx. No extra dependency beyond httpx."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.anthropic.com",
        timeout: float = 35.0,
        max_retries: int = 2,
        backoff_seconds: float = 0.25,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.last_usage: Usage | None = None
        self._client: object | None = None

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        import httpx

        if not self.api_key:
            raise CompletionError("Anthropic isn’t configured. Add the server API key and restart the backend.", 503)
        if not self.model.strip():
            raise CompletionError("Anthropic model id is empty. Set ANTHROPIC_MODEL to a current Claude model.", 503)
        payload = {
            "model": self.model,
            "max_tokens": 1800,
            "temperature": 0,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        client = self._client or httpx.Client(timeout=self.timeout)
        attempt = 0
        try:
            while True:
                try:
                    response = client.post(
                        f"{self.base_url}/v1/messages",
                        headers={
                            "x-api-key": self.api_key,
                            "anthropic-version": "2023-06-01",
                            "content-type": "application/json",
                        },
                        json=payload,
                    )
                except httpx.TimeoutException:
                    if attempt >= self.max_retries:
                        raise CompletionError("Anthropic took too long to respond. Try again shortly.", 504) from None
                except httpx.TransportError:
                    if attempt >= self.max_retries:
                        raise CompletionError("The backend couldn’t connect to Anthropic.") from None
                else:
                    if response.status_code >= 400:
                        if response.status_code not in _RETRYABLE_STATUS or attempt >= self.max_retries:
                            raise _map_status("Anthropic", response.status_code)
                    else:
                        data = response.json()
                        blocks = data.get("content") or []
                        text = "".join(block.get("text", "") for block in blocks if isinstance(block, dict))
                        if not text.strip():
                            raise CompletionError("Anthropic returned an empty or unreadable response.")
                        usage = data.get("usage") or {}
                        self.last_usage = Usage(
                            _as_int(usage.get("input_tokens")),
                            _as_int(usage.get("output_tokens")),
                            False,
                        )
                        return text
                if self.backoff_seconds:
                    time.sleep(self.backoff_seconds * (2 ** attempt))
                attempt += 1
        finally:
            if self._client is None:
                client.close()


class HeuristicLLM:
    """Keyword stand-in used when no provider key is configured."""

    def __init__(self) -> None:
        self.last_usage: Usage | None = None

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        if purpose == "route":
            text = json.dumps(_route(user))
        elif purpose == "tool":
            text = json.dumps(_tool_action(system, user))
        elif purpose == "rag":
            text = _grounded_answer(user)
        elif purpose == "direct":
            text = _direct_answer(user)
        else:
            raise ValueError(f"unknown purpose: {purpose}")
        self.last_usage = Usage(_estimate(system) + _estimate(user), _estimate(text), True)
        return text


def _route(user: str) -> dict[str, str]:
    query = user.lower()
    if re.search(r"\b(confirm)\b.{0,80}\b(pending|token|leave)\b", query):
        return {"route": "tool", "reason": "The user is confirming a leave request."}
    if re.search(r"\b(approve|reject|cancel)\b.{0,40}\bleave request\b", query):
        return {"route": "tool", "reason": "The user wants a leave request updated."}
    if re.search(r"\b(list|show)\b.{0,30}\bleave requests\b", query):
        return {"route": "tool", "reason": "The user wants the leave requests."}
    if re.search(r"\b(file|submit|preview)\b.{0,40}\bleave request\b", query):
        return {"route": "tool", "reason": "The user wants a leave request prepared, not filed."}
    if re.search(r"\b(create|add|make)\b.{0,40}\btask\b", query) or "remind me" in query:
        return {"route": "tool", "reason": "The user wants a task to be created."}
    if re.search(r"\b(list|show|get)\b.{0,20}\btasks?\b", query) or "my tasks" in query:
        return {"route": "tool", "reason": "The user wants the task list."}
    if re.search(
        r"\b(?:current (?:date and time|date|time)|what time is it|today['’]s date|what day is it today)\b",
        query,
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
    original = _request_line(user)
    done = {name for name, _args, _result in _tool_results(user)}

    if re.search(r"\bconfirm\b", request) and ("pending" in request or "token" in request):
        if "confirm_leave_request" in names and "confirm_leave_request" not in done:
            return {
                "action": "call_tool",
                "tool": "confirm_leave_request",
                "arguments": _confirm_leave_arguments(original),
            }
        return {"action": "final", "answer": _confirm_leave_answer(user)}

    if re.search(r"\b(approve|reject)\b.{0,40}\bleave request\b", request):
        if "decide_leave_request" in names and "decide_leave_request" not in done:
            decision = "reject" if "reject" in request else "approve"
            return {
                "action": "call_tool",
                "tool": "decide_leave_request",
                "arguments": {"request_id": _first_int(original), "decision": decision},
            }
        return {"action": "final", "answer": _decide_leave_answer(user)}

    if re.search(r"\bcancel\b.{0,40}\bleave request\b", request):
        if "cancel_leave_request" in names and "cancel_leave_request" not in done:
            return {
                "action": "call_tool",
                "tool": "cancel_leave_request",
                "arguments": {"request_id": _first_int(original)},
            }
        return {"action": "final", "answer": "The leave request was updated."}

    if re.search(r"\b(list|show)\b.{0,30}\bleave requests\b", request):
        if "list_leave_requests" in names and "list_leave_requests" not in done:
            return {"action": "call_tool", "tool": "list_leave_requests", "arguments": {}}
        return {"action": "final", "answer": _list_leave_answer(user)}

    if re.search(r"\b(file|submit|preview)\b.{0,40}\bleave request\b", request):
        if "preview_leave_request" in names and "preview_leave_request" not in done:
            return {
                "action": "call_tool",
                "tool": "preview_leave_request",
                "arguments": _preview_leave_arguments(original),
            }
        return {"action": "final", "answer": _preview_leave_answer(user)}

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


def _preview_leave_arguments(request: str) -> dict[str, str]:
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", request)
    arguments: dict[str, str] = {}
    if len(dates) >= 2:
        arguments["start_date"] = dates[0]
        arguments["end_date"] = dates[1]
    elif len(dates) == 1:
        arguments["start_date"] = dates[0]
        arguments["end_date"] = dates[0]
    reason = re.search(r"(?i)\bbecause\b\s+(.+)$", request)
    arguments["reason"] = reason.group(1).strip().rstrip(".") if reason else "Personal leave requested by the user"
    return arguments


def _confirm_leave_arguments(request: str) -> dict[str, str]:
    pending = re.search(r"(?i)\bpending(?:\s+id)?\s+([0-9a-f]{6,16})\b", request)
    token = re.search(r"(?i)\btoken\s+([A-Za-z0-9_\-]{8,})\b", request)
    return {
        "pending_id": pending.group(1) if pending else "",
        "confirmation_token": token.group(1) if token else "",
    }


def _first_int(request: str) -> int:
    match = re.search(r"\b(\d{1,9})\b", request)
    return int(match.group(1)) if match else 0


def _preview_leave_answer(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "preview_leave_request" and result.get("status") == "pending_confirmation":
            return (
                "I have not filed this leave request. "
                f"Reply with pending id {result.get('pending_id')} and confirmation token "
                f"{result.get('confirmation_token')} to file it."
            )
    return "I could not prepare the leave request."


def _confirm_leave_answer(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "confirm_leave_request" and result.get("status") == "submitted":
            return (
                f"Filed leave request #{result.get('id')} for {result.get('employee_id')} "
                f"({result.get('start_date')} to {result.get('end_date')})."
            )
    return "The leave request was not filed."


def _decide_leave_answer(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "decide_leave_request" and result.get("status") in {"approved", "rejected"}:
            return f"Leave request #{result.get('id')} is {result.get('status')}."
    return "The leave request was not updated."


def _list_leave_answer(user: str) -> str:
    for name, _args, result in reversed(_tool_results(user)):
        if name == "list_leave_requests":
            requests = result.get("requests") or []
            if not requests:
                return "There are no leave requests."
            lines = [
                f"#{item['id']} {item['employee_id']} {item['start_date']} to {item['end_date']} ({item['status']})"
                for item in requests
            ]
            return "Leave requests:\n" + "\n".join(lines)
    return "I could not list the leave requests."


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
    """Build the client selected by settings.resolved_llm_mode.

    OpenRouter, OpenAI, and Anthropic share one call shape. Heuristic is the
    offline stand-in. LLM_FALLBACK=heuristic is opt-in and only runs after a
    timeout or a 429/5xx; it does not hide a bad API key.
    """
    mode = settings.resolved_llm_mode  # type: ignore[attr-defined]
    observed = _observe(_build_inner(settings, mode), settings, mode)
    fallback = getattr(settings, "llm_fallback", "none")
    if fallback == "heuristic" and mode != "heuristic":
        return FallbackLLM(observed, _observe(HeuristicLLM(), settings, "heuristic"))
    return observed


def _build_inner(settings: object, mode: str) -> LLM:
    timeout = float(getattr(settings, "llm_timeout_seconds", 35.0))
    retries = int(getattr(settings, "llm_max_retries", 2))
    backoff = float(getattr(settings, "llm_retry_backoff_seconds", 0.25))
    if mode == "heuristic":
        return HeuristicLLM()
    if mode == "openrouter":
        return OpenRouterLLM(
            api_key=settings.openrouter_api_key.strip(),  # type: ignore[attr-defined]
            model=settings.openrouter_model,  # type: ignore[attr-defined]
            base_url=settings.openrouter_base_url,  # type: ignore[attr-defined]
            timeout=timeout,
            max_retries=retries,
            backoff_seconds=backoff,
        )
    if mode == "openai":
        return OpenAICompatibleLLM(
            api_key=settings.openai_api_key.strip(),  # type: ignore[attr-defined]
            model=settings.openai_model,  # type: ignore[attr-defined]
            base_url=settings.openai_base_url,  # type: ignore[attr-defined]
            label="OpenAI",
            timeout=timeout,
            max_retries=retries,
            backoff_seconds=backoff,
        )
    if mode == "anthropic":
        return AnthropicLLM(
            api_key=settings.anthropic_api_key.strip(),  # type: ignore[attr-defined]
            model=settings.anthropic_model,  # type: ignore[attr-defined]
            base_url=settings.anthropic_base_url,  # type: ignore[attr-defined]
            timeout=timeout,
            max_retries=retries,
            backoff_seconds=backoff,
        )
    raise RuntimeError(f"Unknown LLM mode: {mode}")


def _observe(inner: LLM, settings: object, mode: str) -> ObservedLLM:
    if mode == "openrouter":
        model = settings.openrouter_model  # type: ignore[attr-defined]
    elif mode == "openai":
        model = settings.openai_model  # type: ignore[attr-defined]
    elif mode == "anthropic":
        model = settings.anthropic_model or ""  # type: ignore[attr-defined]
    else:
        model = "heuristic"
    return ObservedLLM(
        inner,
        provider=mode,
        model=model,
        input_usd_per_million=getattr(settings, "llm_input_usd_per_million", None),
        output_usd_per_million=getattr(settings, "llm_output_usd_per_million", None),
    )


class ObservedLLM:
    """Records latency and token usage on the active request trace."""

    def __init__(
        self,
        inner: LLM,
        *,
        provider: str,
        model: str,
        input_usd_per_million: float | None,
        output_usd_per_million: float | None,
    ) -> None:
        self.inner = inner
        self.provider = provider
        self.model = model
        self.input_usd_per_million = input_usd_per_million
        self.output_usd_per_million = output_usd_per_million

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        started = time.perf_counter()
        try:
            text = self.inner.complete(purpose=purpose, system=system, user=user)
        except CompletionError as exc:
            self._record(purpose, (time.perf_counter() - started) * 1000, None, exc.status)
            raise
        self._record(purpose, (time.perf_counter() - started) * 1000, getattr(self.inner, "last_usage", None), None)
        return text

    def _record(self, purpose: str, latency_ms: float, usage: Usage | None, error_status: int | None) -> None:
        trace = current_trace()
        if trace is None:
            return
        prompt = usage.prompt_tokens if usage else None
        completion = usage.completion_tokens if usage else None
        estimated = bool(usage and usage.estimated)
        cost = _price(prompt, completion, estimated, self.input_usd_per_million, self.output_usd_per_million)
        trace.add(
            "llm",
            latency_ms,
            provider=self.provider,
            model=self.model,
            purpose=purpose,
            prompt_tokens=prompt,
            completion_tokens=completion,
            tokens_estimated=estimated or None,
            estimated_cost_usd=cost,
            error_status=error_status,
        )


class FallbackLLM:
    """Try the primary provider, then a fallback after timeout or overload.

    Authentication and bad-request failures are not hidden.
    """

    def __init__(self, primary: LLM, fallback: LLM, statuses: tuple[int, ...] = (429, 502, 503, 504)) -> None:
        self.primary = primary
        self.fallback = fallback
        self.statuses = set(statuses)

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        try:
            return self.primary.complete(purpose=purpose, system=system, user=user)
        except CompletionError as exc:
            if exc.status not in self.statuses:
                raise
            logger.warning("primary model failed with status %s; using the fallback", exc.status)
            return self.fallback.complete(purpose=purpose, system=system, user=user)


def _price(
    prompt: int | None,
    completion: int | None,
    estimated: bool,
    input_usd_per_million: float | None,
    output_usd_per_million: float | None,
) -> float | None:
    if estimated or prompt is None or completion is None:
        return None
    if input_usd_per_million is None or output_usd_per_million is None:
        return None
    return (prompt * input_usd_per_million + completion * output_usd_per_million) / 1_000_000


def _estimate(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def _as_int(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    return None


def _map_status(label: str, status: int) -> CompletionError:
    if status in {401, 403}:
        return CompletionError(
            f"{label} rejected the credentials or access to this model. Check the server configuration."
        )
    if status == 402:
        return CompletionError(f"{label} requires credits for this request. Check that the configured model is free.")
    if status in {404, 410, 503}:
        return CompletionError(
            f"The configured {label} model is unavailable. Try again or change the server model.",
            503,
        )
    if status == 429:
        return CompletionError(f"{label} rate limit reached. Wait before trying again.", 429)
    if status == 400:
        return CompletionError(
            f"{label} rejected the request. Check that the model supports the requested response format."
        )
    if status == 504:
        return CompletionError(f"{label} took too long to respond. Try again shortly.", 504)
    return CompletionError(f"{label} couldn’t complete the request.")
