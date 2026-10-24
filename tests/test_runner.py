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


def test_both_conditions_produce_report_artifacts(tmp_path: Path) -> None:
    import subprocess
    import sys

    from agentpass import manifest

    run_dir = tmp_path / "offline-integration"
    for condition, factory in (
        ("base", "agentpass.agents.base:create_base_agent"),
        ("i1", "agentpass.agents.schema_repair:create_schema_repair_agent"),
    ):
        spec = _spec(run_dir, tmp_path / "cache", FakeLLM())
        spec.condition = condition
        spec.factory = factory
        spec.num_trials = 4
        manifest.update(
            run_dir,
            condition,
            {
                "num_trials": 4,
                "task_ids": spec.task_ids,
                "agent_llm": spec.agent_llm,
                "user_llm": spec.user_llm,
                "agent_temperature": 0.0,
                "user_temperature": 1.0,
                "trial_seeds": trial_seeds(300, 4),
            },
        )
        assert run_condition(spec)["ran"] == 8
    result = subprocess.run(
        [sys.executable, "scripts/make_report.py", str(run_dir)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    summary = json.loads((run_dir / "summary.json").read_text())
    assert summary["complete"] is True
    assert set(summary["conditions"]) == {"base", "i1"}
    assert all(s["n_records"] == 8 for s in summary["conditions"].values())
    assert "pass^4" in (run_dir / "tables.md").read_text()
    assert (run_dir / "figures/fig1_passk_curve.png").stat().st_size > 100
    assert (run_dir / "figures/fig2_task_outcomes.png").stat().st_size > 100
    diagnostics = json.loads((run_dir / "diagnostics.json").read_text())
    assert len(diagnostics["conditions"]["base"]["trials"]) == 8
    assert len((run_dir / "trials.csv").read_text().splitlines()) == 17
    assert (run_dir / "failures.md").exists()
    assert "Cache replay" in result.stdout
