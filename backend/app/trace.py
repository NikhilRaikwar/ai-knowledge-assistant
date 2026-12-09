"""Per-request trace for latency, tokens, and optional cost.

The trace lives in a context variable so the retriever, the model wrapper,
and the MCP client can record spans without threading a logger through
LangGraph. Nothing here records prompt text, document text, or secrets.

Cost is computed only when both of these are true:

- the caller configured USD per million input tokens and output tokens
- the token counts came from the provider, not from a character estimate

Otherwise ``estimated_cost_usd`` is null. A missing price is not zero.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class Span:
    name: str
    latency_ms: float
    attributes: dict[str, Any]


@dataclass
class RequestTrace:
    spans: list[Span] = field(default_factory=list)
    request_latency_ms: float | None = None

    def add(self, name: str, latency_ms: float, **attributes: Any) -> None:
        clean = {key: value for key, value in attributes.items() if value is not None}
        self.spans.append(Span(name=name, latency_ms=round(float(latency_ms), 3), attributes=clean))

    def to_dict(self) -> dict[str, Any]:
        prompt = 0
        completion = 0
        saw_tokens = False
        estimated = False
        cost = 0.0
        priced_spans = 0
        unpriced_model_spans = 0
        for span in self.spans:
            if span.name != "llm":
                continue
            prompt_tokens = span.attributes.get("prompt_tokens")
            completion_tokens = span.attributes.get("completion_tokens")
            if isinstance(prompt_tokens, int):
                prompt += prompt_tokens
                saw_tokens = True
            if isinstance(completion_tokens, int):
                completion += completion_tokens
                saw_tokens = True
            if span.attributes.get("tokens_estimated"):
                estimated = True
            span_cost = span.attributes.get("estimated_cost_usd")
            if isinstance(span_cost, (int, float)) and not isinstance(span_cost, bool):
                cost += float(span_cost)
                priced_spans += 1
            else:
                unpriced_model_spans += 1
        cost_value: float | None = None
        note: str | None = None
        if priced_spans and unpriced_model_spans == 0:
            cost_value = round(cost, 8)
        elif not priced_spans:
            note = (
                "Cost is unset. Set LLM_INPUT_USD_PER_MILLION and "
                "LLM_OUTPUT_USD_PER_MILLION to price a provider model. "
                "Heuristic token counts are character estimates and are not priced."
            )
        else:
            note = "Cost is unset because at least one model call had no price."
        return {
            "spans": [
                {"name": span.name, "latency_ms": span.latency_ms, "attributes": span.attributes}
                for span in self.spans
            ],
            "latency_ms": None if self.request_latency_ms is None else round(self.request_latency_ms, 3),
            "prompt_tokens": prompt if saw_tokens else None,
            "completion_tokens": completion if saw_tokens else None,
            "tokens_estimated": estimated,
            "estimated_cost_usd": cost_value,
            "cost_note": note,
        }


_current: ContextVar[RequestTrace | None] = ContextVar("folio_trace", default=None)


def current_trace() -> RequestTrace | None:
    return _current.get()


@contextmanager
def request_trace() -> Iterator[RequestTrace]:
    trace = RequestTrace()
    token = _current.set(trace)
    try:
        yield trace
    finally:
        _current.reset(token)
