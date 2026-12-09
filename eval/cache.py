"""Disk cache for provider calls, keyed by the exact prompt.

CI runs with ``cache_only`` so a missing entry fails instead of calling a
model. The published eval does not invent judge scores to fill that cache.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


class CacheMiss(KeyError):
    pass


class DiskCache:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._values: dict[str, str] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                self._values[row["key"]] = row["value"]

    def get(self, key: str) -> str | None:
        return self._values.get(key)

    def put(self, key: str, value: str) -> None:
        self._values[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"key": key, "value": value}, ensure_ascii=False) + "\n")


def cache_key(*, model: str, purpose: str, system: str, user: str) -> str:
    payload = json.dumps([model, purpose, system, user], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CachingLLM:
    def __init__(self, inner: object, cache: DiskCache, *, model: str, cache_only: bool) -> None:
        self.inner = inner
        self.cache = cache
        self.model = model
        self.cache_only = cache_only
        self.hits = 0
        self.misses = 0

    def complete(self, *, purpose: str, system: str, user: str) -> str:
        key = cache_key(model=self.model, purpose=purpose, system=system, user=user)
        cached = self.cache.get(key)
        if cached is not None:
            self.hits += 1
            return cached
        if self.cache_only:
            raise CacheMiss(key)
        text = self.inner.complete(purpose=purpose, system=system, user=user)  # type: ignore[attr-defined]
        self.cache.put(key, text)
        self.misses += 1
        self.last_usage = getattr(self.inner, "last_usage", None)
        return text
