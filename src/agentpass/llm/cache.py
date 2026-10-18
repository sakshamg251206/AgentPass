"""Disk cache + rate-limit-aware retries for every LLM call tau2 makes.

tau2 routes agent, user-simulator and NL-judge calls through
`tau2.utils.llm_utils.generate`, which calls the module-level name `completion`
(LiteLLM). `install()` replaces that name with a cached wrapper. The environment
and grader logic are not changed; only the transport is.

Cache key = sha256 of the canonical request: model, messages, tools, tool_choice and
all sampling kwargs **including `seed`**. tau2 gives each trial its own seed, so trial
2 does not replay trial 1. Keying on (model, temperature, prompt) alone would make all
k trials identical and pass^k == pass^1 by construction.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import litellm
from litellm.main import ModelResponse
from opentelemetry import trace

# Transport details that must not change the cache key.
_NOT_IN_KEY = {"num_retries", "api_key", "api_base", "timeout"}
# Errors worth retrying. Everything else (bad request, auth) fails immediately.
TRANSIENT = (
    litellm.RateLimitError,
    litellm.APIConnectionError,
    litellm.Timeout,
    litellm.InternalServerError,
    litellm.ServiceUnavailableError,
)

_tracer = trace.get_tracer("agentpass.llm")


class CacheMiss(RuntimeError):
    """Raised in offline mode when a request is not in the cache."""


def request_key(kwargs: dict[str, Any]) -> str:
    req = {k: v for k, v in kwargs.items() if k not in _NOT_IN_KEY}
    blob = json.dumps(req, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


class DiskCache:
    """One JSON file per request, sharded by key prefix. Safe to resume after a crash."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        p = self._path(key)
        return json.loads(p.read_text()) if p.exists() else None

    def put(self, key: str, value: dict[str, Any]) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(value))
        tmp.replace(p)  # atomic: a crash never leaves a half-written entry


def _retry_after(err: Exception) -> float | None:
    headers = getattr(getattr(err, "response", None), "headers", None) or {}
    try:
        return float(str(headers.get("retry-after")))
    except (TypeError, ValueError):
        return None


def cached_completion(
    cache: DiskCache,
    inner: Callable[..., Any] | None = None,
    offline: bool = False,
    max_attempts: int = 8,
    sleep: Callable[[float], None] = time.sleep,
) -> Callable[..., ModelResponse]:
    def completion(**kwargs: Any) -> ModelResponse:
        key = request_key(kwargs)
        with _tracer.start_as_current_span("llm.call") as span:
            span.set_attribute("llm.model", str(kwargs.get("model")))
            span.set_attribute("llm.cache_key", key)
            hit = cache.get(key)
            span.set_attribute("llm.cache_hit", hit is not None)
            if hit is None:
                if offline:
                    raise CacheMiss(f"offline and not cached: {key}")
                call = {k: v for k, v in kwargs.items() if k != "num_retries"}
                for attempt in range(max_attempts):
                    t0 = time.perf_counter()
                    try:
                        resp = (inner or litellm.completion)(**call, num_retries=0)
                        break
                    except TRANSIENT as e:
                        if attempt == max_attempts - 1:
                            raise
                        wait = _retry_after(e) or min(120.0, 2.0 ** (attempt + 1))
                        span.add_event("retry", {"error": type(e).__name__, "wait_s": wait})
                        sleep(wait)
                hit = {"response": resp.to_dict(), "latency_s": time.perf_counter() - t0}
                cache.put(key, hit)
            usage = hit["response"].get("usage") or {}
            span.set_attribute("llm.latency_s", float(hit["latency_s"]))
            span.set_attribute("llm.prompt_tokens", int(usage.get("prompt_tokens") or 0))
            span.set_attribute("llm.completion_tokens", int(usage.get("completion_tokens") or 0))
            return ModelResponse(**hit["response"])

    return completion


def install(
    cache: DiskCache, offline: bool = False, inner: Callable[..., Any] | None = None
) -> None:
    """Route all tau2 LLM calls through the cache."""
    import tau2.utils.llm_utils as llm_utils

    llm_utils.completion = cached_completion(cache, inner=inner, offline=offline)
