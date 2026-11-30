from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest
from openai import APIStatusError, APITimeoutError

from app.agent.graph import build_graph
from app.llm import CompletionError, OpenRouterLLM


def _provider(respond):
    llm = OpenRouterLLM(api_key="", model="test", base_url="https://example.invalid/v1")
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=respond)))
    return llm


@pytest.mark.parametrize(
    ("upstream", "expected_status", "message"),
    [(401, 502, "credentials"), (404, 503, "unavailable"), (429, 429, "rate limit"), (402, 502, "credits")],
)
def test_openrouter_errors_do_not_leak_or_retry(upstream, expected_status, message):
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
