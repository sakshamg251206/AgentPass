"""Aggregate trial records + traces into summary.json numbers. No number is typed by hand."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from agentpass.metrics.passk import bootstrap_ci, pass_hat_k_task
from agentpass.tracing.otel import read_spans
from agentpass.usersim_rule import user_sim_error


def load_records(run_dir: Path) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for cdir in sorted((run_dir / "sims").glob("*")):
        if not cdir.is_dir():
            continue
        out[cdir.name] = [json.loads(p.read_text()) for p in sorted(cdir.glob("*.json"))]
    return out


def is_success(r: dict[str, Any]) -> bool:
    return r["reward"] is not None and abs(float(r["reward"]) - 1.0) <= 1e-6


def task_counts(
    recs: list[dict[str, Any]], exclude_user_errors: bool
) -> dict[str, tuple[int, int]]:
    """task_id -> (n, c) after applying the user-sim rule."""
    nc: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in recs:
        if exclude_user_errors and user_sim_error(r):
            continue
        nc[r["task_id"]][0] += 1
        nc[r["task_id"]][1] += is_success(r)
    return {t: (n, c) for t, (n, c) in nc.items()}


def passk_table(counts: dict[str, tuple[int, int]], ks: list[int], seed: int = 0) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k in ks:
        per_task = [pass_hat_k_task(n, c, k) for n, c in counts.values() if n >= k]
        if not per_task:
            out[f"pass^{k}"] = {"mean": None, "ci95": None, "n_tasks": 0}
            continue
        lo, hi = bootstrap_ci(per_task, seed=seed)
        out[f"pass^{k}"] = {
            "mean": float(np.mean(per_task)),
            "ci95": [lo, hi],
            "n_tasks": len(per_task),
        }
    return out


def _ancestor_names(span: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> set[str]:
    names, p = set(), span.get("parent_id")
    while p and p in by_id:
        names.add(by_id[p]["name"])
        p = by_id[p].get("parent_id")
    return names


def trace_costs(trace_file: Path) -> dict[str, float]:
    """Per-trial cost from spans. Latency is the original (uncached) call latency."""
    spans: list[dict[str, Any]] = read_spans(trace_file) if trace_file.exists() else []
    by_id = {str(s["span_id"]): s for s in spans}
    c: dict[str, float] = defaultdict(float)
    for s in spans:
        a = s["attributes"]
        if s["name"] == "llm.call":
            who = "agent" if "agent.turn" in _ancestor_names(s, by_id) else "user"
            c[f"{who}_llm_calls"] += 1
            cached = a.get("llm.cache_hit")
            if cached is True:
                c["llm_cache_hits"] += 1
            elif cached is False:
                c["llm_live_calls"] += 1
                c["live_llm_seconds"] += a.get("llm.latency_s", 0.0)
            else:
                c["llm_cache_unknown"] += 1
            c[f"{who}_prompt_tokens"] += a.get("llm.prompt_tokens", 0)
            c[f"{who}_completion_tokens"] += a.get("llm.completion_tokens", 0)
            c[f"{who}_llm_seconds"] += a.get("llm.latency_s", 0.0)
        elif s["name"] == "i1.repair":
            c["i1_repairs"] += 1
            c["i1_repaired"] += bool(a.get("i1.repaired"))
        elif s["name"] == "agent.turn":
            c["agent_turns"] += 1
    return dict(c)


COST_KEYS = [
    "llm_cache_hits",
    "llm_live_calls",
    "llm_cache_unknown",
    "live_llm_seconds",
    "agent_llm_calls",
    "agent_prompt_tokens",
    "agent_completion_tokens",
    "agent_llm_seconds",
    "user_llm_calls",
    "agent_turns",
    "i1_repairs",
    "i1_repaired",
]


def cost_table(run_dir: Path, cond: str, recs: list[dict[str, Any]]) -> dict[str, Any]:
    """Mean per task (averaging that task's trials first), with bootstrap CI over tasks."""
    per_task: dict[str, list[dict[str, float]]] = defaultdict(list)
    for r in recs:
        f = run_dir / "traces" / cond / f"{r['task_id']}__t{r['trial']}.jsonl"
        per_task[r["task_id"]].append({**trace_costs(f), "wall_seconds": r.get("wall_s") or 0.0})
    out = {}
    for key in [*COST_KEYS, "wall_seconds"]:
        vals = [float(np.mean([t.get(key, 0.0) for t in trials])) for trials in per_task.values()]
        out[key] = (
            {"mean": float(np.mean(vals)), "ci95": list(bootstrap_ci(vals))}
            if vals
            else {"mean": None, "ci95": None}
        )
    return out


def trace_accounting(run_dir: Path, cond: str, recs: list[dict[str, Any]]) -> dict[str, Any]:
    totals: dict[str, int] = {
        "cache_hits": 0,
        "live_calls": 0,
        "unknown_cache_status": 0,
        "missing_traces": 0,
    }
    for record in recs:
        path = run_dir / "traces" / cond / f"{record['task_id']}__t{record['trial']}.jsonl"
        if not path.exists():
            totals["missing_traces"] += 1
            continue
        costs = trace_costs(path)
        totals["cache_hits"] += int(costs.get("llm_cache_hits", 0))
        totals["live_calls"] += int(costs.get("llm_live_calls", 0))
        totals["unknown_cache_status"] += int(costs.get("llm_cache_unknown", 0))
    known = totals["cache_hits"] + totals["live_calls"]
    return {**totals, "cache_hit_rate": totals["cache_hits"] / known if known else None}


def summarize(run_dir: Path) -> dict[str, Any]:
    by_cond = load_records(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    summary: dict[str, Any] = {"run_id": run_dir.name, "conditions": {}, "complete": True}
    unexpected = set(by_cond) - set(manifest["conditions"])
    if unexpected:
        raise ValueError(f"Conditions absent from manifest: {sorted(unexpected)}")
    for cond, meta in manifest["conditions"].items():
        recs = by_cond.setdefault(cond, [])
        expected = {
            (task, trial) for task in meta["task_ids"] for trial in range(meta["num_trials"])
        }
        seen: set[tuple[str, int]] = set()
        for r in recs:
            key = (r["task_id"], r["trial"])
            if key not in expected:
                raise ValueError(f"Unexpected trial in {cond}: {key}")
            if key in seen:
                raise ValueError(f"Duplicate trial in {cond}: {key}")
            seen.add(key)
        missing = [{"task_id": t, "trial": i} for t, i in sorted(expected - seen)]
        summary["complete"] = summary["complete"] and not missing
        n_trials = int(manifest["conditions"][cond]["num_trials"])
        ks = [k for k in (1, 2, 4) if k <= n_trials]
        terms: dict[str, int] = defaultdict(int)
        rules: dict[str, int] = defaultdict(int)
        for r in recs:
            terms[r["termination_reason"]] += 1
            if rule := user_sim_error(r):
                rules[rule] += 1
        primary = task_counts(recs, exclude_user_errors=True)
        summary["conditions"][cond] = {
            "n_records": len(recs),
            "missing_trials": missing,
            "expected_records": n_trials * len(manifest["conditions"][cond]["task_ids"]),
            "n_tasks": len({r["task_id"] for r in recs}),
            "passk": passk_table(primary, ks),
            "passk_curve": passk_table(primary, list(range(1, n_trials + 1))),
            "passk_usersim_as_failure": passk_table(task_counts(recs, False), ks),
            "per_task_successes": {t: list(nc) for t, nc in sorted(primary.items())},
            "terminations": dict(terms),
            "user_sim_errors": dict(rules),
            "agent_crashes": terms.get("agent_crash", 0),
            "cost_per_task": cost_table(run_dir, cond, recs),
            "trace_accounting": trace_accounting(run_dir, cond, recs),
            "manifest": {
                k: manifest["conditions"][cond][k]
                for k in (
                    "agent_llm",
                    "user_llm",
                    "agent_temperature",
                    "user_temperature",
                    "trial_seeds",
                    "git_commit",
                )
            },
        }
    if "base" in by_cond:
        summary["paired_vs_base"] = paired_vs_base(summary)
    return summary


def paired_vs_base(summary: dict[str, Any]) -> dict[str, Any]:
    """Per-task difference in success rate (c/n), condition minus base; bootstrap over tasks."""
    base = summary["conditions"]["base"]["per_task_successes"]
    out = {}
    for cond, s in summary["conditions"].items():
        if cond == "base":
            continue
        common = sorted(set(base) & set(s["per_task_successes"]))
        d = [
            s["per_task_successes"][t][1] / s["per_task_successes"][t][0] - base[t][1] / base[t][0]
            for t in common
        ]
        out[cond] = {
            "mean_diff_success_rate": float(np.mean(d)) if d else None,
            "ci95": list(bootstrap_ci(d)) if d else None,
            "n_tasks": len(common),
            "tasks_better": int(sum(x > 0 for x in d)),
            "tasks_worse": int(sum(x < 0 for x in d)),
        }
    return out
