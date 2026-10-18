from pathlib import Path
from typing import Any

import httpx
import litellm
import pytest
from litellm.main import ModelResponse

from agentpass.llm.cache import CacheMiss, DiskCache, cached_completion, request_key

REQ: dict[str, Any] = {
    "model": "openai/fake",
    "messages": [{"role": "user", "content": "hi"}],
    "temperature": 0.0,
    "seed": 1,
}


class FakeLLM:
    def __init__(self, fail_times: int = 0) -> None:
        self.calls = 0
        self.fail_times = fail_times

    def __call__(self, **kwargs: Any) -> ModelResponse:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise litellm.RateLimitError("slow down", llm_provider="groq", model="m")
        return ModelResponse(
            choices=[{"message": {"role": "assistant", "content": f"seed={kwargs['seed']}"}}],
            usage={"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
        )


def test_hit_avoids_second_call(tmp_path: Path) -> None:
    llm = FakeLLM()
    f = cached_completion(DiskCache(tmp_path), inner=llm)
    a, b = f(**REQ), f(**REQ)
    assert llm.calls == 1
    assert a.choices[0].message.content == b.choices[0].message.content == "seed=1"


def test_seed_is_part_of_key(tmp_path: Path) -> None:
    # Different trial seeds must not share a cache entry (else all k trials are identical).
    llm = FakeLLM()
    f = cached_completion(DiskCache(tmp_path), inner=llm)
    f(**REQ)
    f(**{**REQ, "seed": 2})
    assert llm.calls == 2
    assert request_key(REQ) != request_key({**REQ, "seed": 2})


def test_transport_args_not_in_key() -> None:
    assert request_key(REQ) == request_key({**REQ, "api_key": "x", "num_retries": 5})


def test_retries_rate_limit_then_succeeds(tmp_path: Path) -> None:
    llm, waits = FakeLLM(fail_times=2), list[float]()
    f = cached_completion(DiskCache(tmp_path), inner=llm, sleep=waits.append)
    assert f(**REQ).choices[0].message.content == "seed=1"
    assert llm.calls == 3 and waits == [2.0, 4.0]


def test_gives_up_after_max_attempts(tmp_path: Path) -> None:
    f = cached_completion(
        DiskCache(tmp_path), inner=FakeLLM(fail_times=99), max_attempts=3, sleep=lambda s: None
    )
    with pytest.raises(litellm.RateLimitError):
        f(**REQ)


def test_bad_request_is_not_retried(tmp_path: Path) -> None:
    calls = []

    def bad(**kwargs: Any) -> ModelResponse:
        calls.append(1)
        raise litellm.BadRequestError("nope", model="m", llm_provider="openai")

    with pytest.raises(litellm.BadRequestError):
        cached_completion(DiskCache(tmp_path), inner=bad)(**REQ)
    assert len(calls) == 1


def test_offline_mode_raises_on_miss_and_replays_hits(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)
    cached_completion(cache, inner=FakeLLM())(**REQ)
    offline = cached_completion(cache, inner=FakeLLM(fail_times=99), offline=True)
    assert offline(**REQ).choices[0].message.content == "seed=1"
    with pytest.raises(CacheMiss):
        offline(**{**REQ, "seed": 9})


def test_retry_after_header_is_honoured(tmp_path: Path) -> None:
    resp = httpx.Response(
        429, headers={"retry-after": "7"}, request=httpx.Request("POST", "http://x")
    )
    state = {"n": 0}

    def flaky(**kwargs: Any) -> ModelResponse:
        state["n"] += 1
        if state["n"] == 1:
            raise litellm.RateLimitError("429", llm_provider="groq", model="m", response=resp)
        return FakeLLM()(**kwargs)

    waits: list[float] = []
    cached_completion(DiskCache(tmp_path), inner=flaky, sleep=waits.append)(**REQ)
    assert waits == [7.0]
