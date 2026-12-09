from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import httpx
import pytest
from openai import APIStatusError, APITimeoutError

from app.agent.graph import build_graph
from app.config import Settings
from app.llm import AnthropicLLM, CompletionError, FallbackLLM, ObservedLLM, OpenRouterLLM, Usage
from app.logging_config import JsonFormatter
from app.trace import request_trace


def _provider(respond, **kwargs):
    llm = OpenRouterLLM(
        api_key="",
        model="test",
        base_url="https://example.invalid/v1",
        max_retries=kwargs.get("max_retries", 0),
        backoff_seconds=0,
    )
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=respond)))
    return llm


@pytest.mark.parametrize(
    ("upstream", "expected_status", "message"),
    [(401, 502, "credentials"), (404, 503, "unavailable"), (429, 429, "rate limit"), (402, 502, "credits")],
)
def test_openrouter_errors_do_not_leak(upstream, expected_status, message):
    calls = []
    request = httpx.Request("POST", "https://example.invalid/v1/chat/completions")

    def fail(**kwargs):
        calls.append(kwargs)
        raise APIStatusError("private-upstream-value", response=httpx.Response(upstream, request=request), body=None)

    with pytest.raises(CompletionError, match=message) as exc:
        _provider(fail).complete(purpose="route", system="Route", user="Hello")
    assert exc.value.status == expected_status
    assert "private-upstream-value" not in str(exc.value)
    assert len(calls) == 1
    assert calls[0]["response_format"] == {"type": "json_object"}


def test_openrouter_timeout():
    def fail(**kwargs):
        raise APITimeoutError(httpx.Request("POST", "https://example.invalid"))

    with pytest.raises(CompletionError, match="too long") as exc:
        _provider(fail).complete(purpose="direct", system="Hello", user="Hello")
    assert exc.value.status == 504


def test_missing_key_does_not_switch_to_heuristic():
    llm = OpenRouterLLM(api_key="", model="test", base_url="https://example.invalid")
    with pytest.raises(CompletionError, match="isn’t configured") as exc:
        llm.complete(purpose="route", system="Route", user="Hello")
    assert exc.value.status == 503


async def test_malformed_openrouter_route_does_not_run_retrieval():
    result = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="not JSON"))])
    graph = build_graph(_provider(lambda **_: result), None, None)
    with pytest.raises(CompletionError, match="invalid routing data"):
        await graph.ainvoke({"query": "What is our leave policy?"})


def test_transient_errors_retry_and_auth_errors_do_not():
    request = httpx.Request("POST", "https://example.invalid/v1/chat/completions")

    def script(status: int):
        calls = []

        def fail(**kwargs):
            calls.append(kwargs)
            raise APIStatusError("private-upstream-value", response=httpx.Response(status, request=request), body=None)

        return calls, fail

    limited, fail_limited = script(429)
    with pytest.raises(CompletionError, match="rate limit") as exc:
        _provider(fail_limited, max_retries=2).complete(purpose="direct", system="s", user="u")
    assert exc.value.status == 429
    assert len(limited) == 3
    assert "private-upstream-value" not in str(exc.value)

    denied, fail_denied = script(401)
    with pytest.raises(CompletionError, match="credentials"):
        _provider(fail_denied, max_retries=2).complete(purpose="direct", system="s", user="u")
    assert len(denied) == 1


def test_anthropic_reads_usage_and_requires_a_model():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "test-key"
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "{\"route\": \"direct\", \"reason\": \"hi\"}"}],
                "usage": {"input_tokens": 11, "output_tokens": 4},
            },
        )

    llm = AnthropicLLM(api_key="test-key", model="claude-test", max_retries=0, backoff_seconds=0)
    llm._client = httpx.Client(transport=httpx.MockTransport(handler))
    text = llm.complete(purpose="route", system="sys", user="hello")
    assert "direct" in text
    assert llm.last_usage is not None
    assert llm.last_usage.prompt_tokens == 11
    assert llm.last_usage.completion_tokens == 4
    llm._client.close()

    empty = AnthropicLLM(api_key="test-key", model=" ")
    with pytest.raises(CompletionError, match="ANTHROPIC_MODEL") as exc:
        empty.complete(purpose="direct", system="s", user="u")
    assert exc.value.status == 503


def test_fallback_hides_overload_and_not_a_bad_key():
    class Boom:
        def complete(self, *, purpose: str, system: str, user: str) -> str:
            raise CompletionError("overloaded", 503)

    class Ok:
        def complete(self, *, purpose: str, system: str, user: str) -> str:
            return "fallback"

    assert FallbackLLM(Boom(), Ok()).complete(purpose="direct", system="s", user="u") == "fallback"

    class Auth:
        def complete(self, *, purpose: str, system: str, user: str) -> str:
            raise CompletionError("credentials", 401)

    with pytest.raises(CompletionError, match="credentials"):
        FallbackLLM(Auth(), Ok()).complete(purpose="direct", system="s", user="u")


def test_priced_trace_needs_a_configured_rate():
    class Inner:
        def __init__(self) -> None:
            self.last_usage = Usage(1_000_000, 1_000_000, False)

        def complete(self, *, purpose: str, system: str, user: str) -> str:
            return "ok"

    with request_trace() as trace:
        ObservedLLM(Inner(), provider="openai", model="gpt-4o-mini", input_usd_per_million=None, output_usd_per_million=None).complete(
            purpose="direct", system="s", user="u"
        )
        assert trace.to_dict()["estimated_cost_usd"] is None
    with request_trace() as priced:
        ObservedLLM(Inner(), provider="openai", model="gpt-4o-mini", input_usd_per_million=0.15, output_usd_per_million=0.60).complete(
            purpose="direct", system="s", user="u"
        )
        body = priced.to_dict()
    assert body["estimated_cost_usd"] == pytest.approx(0.75)
    assert body["prompt_tokens"] == 1_000_000
    assert body["tokens_estimated"] is False


def test_json_log_includes_folio_and_not_the_message_body():
    record = logging.LogRecord("folio", logging.INFO, __file__, 1, "chat completed", (), None)
    record.folio = {"route": "rag", "latency_ms": 1.2}
    line = JsonFormatter().format(record)
    payload = json.loads(line)
    assert payload["message"] == "chat completed"
    assert payload["folio"]["route"] == "rag"
    assert "document text" not in line


def test_auto_mode_prefers_openai_when_that_is_the_only_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    settings = Settings(llm_mode="auto", openrouter_api_key="", openai_api_key="sk-test", anthropic_api_key="")
    assert settings.resolved_llm_mode == "openai"
