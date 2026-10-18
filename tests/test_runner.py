"""Offline runner test: real tau2 mock env, user simulator and agent code; fake LLM transport."""

import json
from pathlib import Path
from typing import Any

from litellm.main import ModelResponse

from agentpass.runner import RunSpec, run_condition, trial_seeds
from agentpass.tracing import otel


class FakeLLM:
    """Agent answers with one valid tool call, then text; user states request, then stops."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, **kw: Any) -> ModelResponse:
        self.calls += 1
        msgs = kw["messages"]
        if kw["model"] == "openai/fake-user":
            said = sum(m["role"] == "assistant" for m in msgs)  # user sim sees itself as assistant
            text = "Please create a task 'Milk' for user_1." if said == 0 else "###STOP###"
            msg: dict[str, Any] = {"role": "assistant", "content": text}
        elif any(m["role"] == "tool" for m in msgs):
            msg = {"role": "assistant", "content": "Done, task created."}
        else:
            args = json.dumps({"user_id": "user_1", "title": "Milk"})
            msg = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "c1",
                        "type": "function",
                        "function": {"name": "create_task", "arguments": args},
                    }
                ],
            }
        return ModelResponse(
            model="fake",
            choices=[{"message": msg, "finish_reason": "stop"}],
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )


def _spec(run_dir: Path, cache: Path, inner: Any, offline: bool = False) -> RunSpec:
    return RunSpec(
        run_dir=run_dir,
        condition="base",
        factory="agentpass.agents.base:create_base_agent",
        domain="mock",
        task_ids=["create_task_1", "impossible_task_1"],
        num_trials=2,
        agent_llm="openai/fake-agent",
        agent_llm_args={"temperature": 0.0},
        user_llm="openai/fake-user",
        user_llm_args={"temperature": 1.0},
        cache_dir=cache,
        inner=inner,
        offline=offline,
    )


def test_seeds_match_tau2_scheme() -> None:
    import random

    random.seed(300)
    assert trial_seeds(300, 4) == [random.randint(0, 1_000_000) for _ in range(4)]


def test_run_resume_and_offline_replay(tmp_path: Path) -> None:
    llm = FakeLLM()
    stats = run_condition(_spec(tmp_path / "r1", tmp_path / "cache", llm))
    assert stats == {"ran": 4, "skipped": 0, "infra": 0}
    recs = [json.loads(p.read_text()) for p in sorted((tmp_path / "r1/sims/base").glob("*.json"))]
    assert {r["seed"] for r in recs} == set(trial_seeds(300, 2))
    assert all(r["simulation"] for r in recs)
    by_task = {r["task_id"]: r["reward"] for r in recs}
    assert by_task["create_task_1"] in (0.0, 1.0)

    # resume: nothing re-run, no LLM calls
    n = llm.calls
    assert run_condition(_spec(tmp_path / "r1", tmp_path / "cache", llm))["skipped"] == 4
    assert llm.calls == n

    # reproducible from cache alone: fresh run dir, offline, identical rewards
    run_condition(_spec(tmp_path / "r2", tmp_path / "cache", None, offline=True))
    recs2 = [json.loads(p.read_text()) for p in sorted((tmp_path / "r2/sims/base").glob("*.json"))]
    assert [r["reward"] for r in recs2] == [r["reward"] for r in recs]

    spans = otel.read_spans(tmp_path / "r1/traces/base/create_task_1__t0.jsonl")
    names = {s["name"] for s in spans}
    assert {"simulation", "agent.turn", "llm.call", "tool.call", "tool.result"} <= names
