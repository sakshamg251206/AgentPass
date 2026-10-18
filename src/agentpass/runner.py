"""Run one condition over a task subset, k trials each, resumably.

One JSON record per trial at  <run_dir>/sims/<condition>/<task_id>__t<trial>.json
One span file per trial at    <run_dir>/traces/<condition>/<task_id>__t<trial>.jsonl
A trial whose record exists is skipped, so a crashed or rate-limited run just resumes.
"""

from __future__ import annotations

import importlib
import json
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from opentelemetry import trace
from tau2.data_model.simulation import TextRunConfig
from tau2.registry import registry
from tau2.runner.batch import run_single_task
from tau2.runner.helpers import get_tasks

from agentpass.agents.base import AgentCrash
from agentpass.llm import cache as llm_cache
from agentpass.tracing import otel

tracer = trace.get_tracer("agentpass.runner")


def trial_seeds(base_seed: int, num_trials: int) -> list[int]:
    """Same per-trial seeds tau2's run_domain derives (random.seed(s); randint per trial)."""
    rng = random.Random(base_seed)
    return [rng.randint(0, 1_000_000) for _ in range(num_trials)]


@dataclass
class RunSpec:
    run_dir: Path
    condition: str
    factory: str  # "module:function"
    domain: str
    task_ids: list[str]
    num_trials: int
    agent_llm: str
    agent_llm_args: dict[str, Any]
    user_llm: str
    user_llm_args: dict[str, Any]
    seed: int = 300
    max_steps: int = 200
    max_errors: int = 10
    offline: bool = False
    cache_dir: Path = Path(".cache/llm")
    inner: Callable[..., Any] | None = None  # tests inject a fake LLM here
    stats: dict[str, int] = field(default_factory=lambda: {"ran": 0, "skipped": 0, "infra": 0})


def _load_factory(path: str) -> Callable[..., Any]:
    mod, fn = path.split(":")
    return getattr(importlib.import_module(mod), fn)  # type: ignore[no-any-return]


def _is_user_side(exc: BaseException) -> bool:
    """Exception raised from inside tau2's user simulator (not the agent)."""
    tb = exc.__traceback__
    while tb is not None:
        if "/tau2/user/" in tb.tb_frame.f_code.co_filename:
            return True
        tb = tb.tb_next
    return False


def run_condition(spec: RunSpec) -> dict[str, int]:
    llm_cache.install(llm_cache.DiskCache(spec.cache_dir), offline=spec.offline, inner=spec.inner)
    exporter = otel.setup()
    try:
        registry.register_agent_factory(_load_factory(spec.factory), f"agentpass_{spec.condition}")
    except ValueError:  # already registered in this process (same condition -> same factory)
        pass
    cfg = TextRunConfig(
        domain=spec.domain,
        agent=f"agentpass_{spec.condition}",
        llm_agent=spec.agent_llm,
        llm_args_agent=spec.agent_llm_args,
        user="user_simulator",
        llm_user=spec.user_llm,
        llm_args_user=spec.user_llm_args,
        max_steps=spec.max_steps,
        max_errors=spec.max_errors,
        seed=spec.seed,
    )
    tasks = {t.id: t for t in get_tasks(spec.domain)}
    seeds = trial_seeds(spec.seed, spec.num_trials)
    sims = spec.run_dir / "sims" / spec.condition
    traces = spec.run_dir / "traces" / spec.condition
    sims.mkdir(parents=True, exist_ok=True)
    for task_id in spec.task_ids:
        for trial, seed in enumerate(seeds):
            out = sims / f"{task_id}__t{trial}.json"
            if out.exists():
                spec.stats["skipped"] += 1
                continue
            exporter.open(traces / f"{task_id}__t{trial}.jsonl")
            record = _run_one(cfg, tasks[task_id], spec, trial, seed)
            if record is not None:
                out.write_text(json.dumps(record, default=str))
                spec.stats["ran"] += 1
            else:
                spec.stats["infra"] += 1
    exporter.shutdown()
    return spec.stats


def _run_one(
    cfg: TextRunConfig, task: Any, spec: RunSpec, trial: int, seed: int
) -> dict[str, Any] | None:
    base = {"task_id": task.id, "trial": trial, "seed": seed, "condition": spec.condition}
    t0 = time.perf_counter()
    with tracer.start_as_current_span("simulation") as span:
        for k, v in base.items():
            span.set_attribute(f"sim.{k}", v)
        try:
            sim = run_single_task(cfg, task, seed=seed)
        except AgentCrash as e:
            span.set_attribute("sim.termination", "agent_crash")
            return {
                **base,
                "reward": 0.0,
                "termination_reason": "agent_crash",
                "error": str(e),
                "wall_s": time.perf_counter() - t0,
                "simulation": None,
            }
        except llm_cache.TRANSIENT as e:  # retries exhausted: infra, re-run on resume
            span.record_exception(e)
            return None
        except Exception as e:
            if not _is_user_side(e):
                raise
            span.set_attribute("sim.termination", "user_sim_exception")
            return {
                **base,
                "reward": None,
                "termination_reason": "user_sim_exception",
                "error": f"{type(e).__name__}: {e}",
                "wall_s": time.perf_counter() - t0,
                "simulation": None,
            }
        reward = sim.reward_info.reward if sim.reward_info else 0.0
        span.set_attribute("sim.reward", reward)
        span.set_attribute("sim.termination", sim.termination_reason.value)
        return {
            **base,
            "reward": reward,
            "termination_reason": sim.termination_reason.value,
            "error": None,
            "wall_s": time.perf_counter() - t0,
            "simulation": json.loads(sim.model_dump_json()),
        }
