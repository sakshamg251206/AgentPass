"""Run one condition. Resumable; re-running replays from the LLM cache.

  uv run python scripts/run_condition.py --run-id min-mock-qwen3-1.7b --condition base \
      --domain mock --model qwen3-1.7b --trials 4
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from agentpass import data

data.use()
data.fetch()

from agentpass import manifest  # noqa: E402
from agentpass.runner import RunSpec, run_condition, trial_seeds  # noqa: E402


def task_ids(domain: str, subsets: dict[str, Any]) -> list[str]:
    from tau2.runner.helpers import get_tasks

    if domain == "mock":
        return [t.id for t in get_tasks("mock")]
    from agentpass.subsets import retail_subset

    return retail_subset(**subsets[domain])


def served_models(api_base: str) -> list[str]:
    """llama-server ignores the request's `model` field, so record what is actually loaded."""
    import httpx

    r = httpx.get(api_base.rstrip("/") + "/models", timeout=10)
    r.raise_for_status()
    return [m["id"] for m in r.json()["data"]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--condition", required=True)
    ap.add_argument("--domain", default="mock")
    ap.add_argument("--model", required=True)
    ap.add_argument("--trials", type=int, default=4)
    ap.add_argument("--tasks", nargs="*", help="override task ids (smoke tests)")
    ap.add_argument("--offline", action="store_true", help="cache only; fail on any miss")
    a = ap.parse_args()

    models = yaml.safe_load(Path("configs/models.yaml").read_text())
    conditions = yaml.safe_load(Path("configs/conditions.yaml").read_text())
    subsets = yaml.safe_load(Path("configs/subsets.yaml").read_text())
    agent, user = models["agents"][a.model], models["user"]
    ids = a.tasks or task_ids(a.domain, subsets)
    spec = RunSpec(
        run_dir=Path("results") / a.run_id,
        condition=a.condition,
        factory=conditions[a.condition],
        domain=a.domain,
        task_ids=ids,
        num_trials=a.trials,
        agent_llm=agent["llm"],
        agent_llm_args=agent["llm_args"],
        user_llm=user["llm"],
        user_llm_args=user["llm_args"],
        offline=a.offline,
    )
    served: list[str] = []
    if "api_base" in agent["llm_args"] and not a.offline:
        served = served_models(agent["llm_args"]["api_base"])
        want = agent["llm"].split("/", 1)[1]
        if want not in served:
            raise SystemExit(f"gateway serves {served}, config wants {want}; refusing to run")
    safe = {k: v for k, v in agent["llm_args"].items() if k != "api_key"}
    manifest.update(
        spec.run_dir,
        a.condition,
        {
            "domain": a.domain,
            "task_ids": ids,
            "num_trials": a.trials,
            "base_seed": spec.seed,
            "trial_seeds": trial_seeds(spec.seed, a.trials),
            "max_steps": spec.max_steps,
            "max_errors": spec.max_errors,
            "agent_model": a.model,
            "agent_llm": agent["llm"],
            "agent_llm_args": safe,
            "agent_factory": conditions[a.condition],
            "user_llm": user["llm"],
            "user_llm_args": user["llm_args"],
            "agent_temperature": agent["llm_args"].get("temperature"),
            "user_temperature": user["llm_args"].get("temperature"),
            "served_models": served,
        },
    )
    print(json.dumps(run_condition(spec)))


if __name__ == "__main__":
    main()
