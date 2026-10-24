"""Descriptive evidence from grader records; no inferred causal failure labels."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from agentpass.report import is_success, load_records
from agentpass.usersim_rule import user_sim_error


def diagnose_trial(record: dict[str, Any]) -> dict[str, Any]:
    """Extract grader signals and assistant-side tool errors without changing rewards."""
    simulation = record.get("simulation") or {}
    reward_info = simulation.get("reward_info") or {}
    breakdown = reward_info.get("reward_breakdown") or {}
    errors = [
        str(m.get("content") or "")
        for m in simulation.get("messages", [])
        if m.get("role") == "tool" and m.get("requestor") == "assistant" and m.get("error")
    ]
    return {
        "task_id": record["task_id"],
        "trial": record["trial"],
        "reward": record["reward"],
        "success": is_success(record),
        "user_sim_error": user_sim_error(record),
        "termination_reason": record["termination_reason"],
        "failed_reward_components": sorted(k for k, v in breakdown.items() if float(v) < 1 - 1e-6),
        "assistant_tool_errors": len(errors),
        "tool_error_messages": sorted(set(errors)),
    }


def build_diagnostics(run_dir: Path) -> dict[str, Any]:
    conditions: dict[str, Any] = {}
    manifest = json.loads((run_dir / "manifest.json").read_text())
    records = load_records(run_dir)
    for condition, meta in manifest["conditions"].items():
        trials = [diagnose_trial(r) for r in records.get(condition, [])]
        for trial in trials:
            trial["record"] = f"sims/{condition}/{trial['task_id']}__t{trial['trial']}.json"
        signals: Counter[str] = Counter()
        for trial in trials:
            if not trial["success"] and not trial["user_sim_error"]:
                signals.update(trial["failed_reward_components"])
        conditions[condition] = {
            "failed_component_counts": dict(sorted(signals.items())),
            "assistant_tool_errors": sum(t["assistant_tool_errors"] for t in trials),
            "trials_with_tool_errors": sum(t["assistant_tool_errors"] > 0 for t in trials),
            "tasks": {
                task: {
                    "outcomes": [
                        next(
                            (
                                "excluded"
                                if t["user_sim_error"]
                                else "success"
                                if t["success"]
                                else "failure"
                                for t in trials
                                if t["task_id"] == task and t["trial"] == i
                            ),
                            "missing",
                        )
                        for i in range(meta["num_trials"])
                    ]
                }
                for task in meta["task_ids"]
            },
            "trials": trials,
        }
    return {"run_id": run_dir.name, "conditions": conditions}


def write_diagnostics(run_dir: Path) -> dict[str, Any]:
    """Write JSON, CSV and a linked failure inventory for an archived run."""
    diagnostics = build_diagnostics(run_dir)
    (run_dir / "diagnostics.json").write_text(json.dumps(diagnostics, indent=2, allow_nan=False))
    rows = [
        {"condition": c, **t}
        for c, data in diagnostics["conditions"].items()
        for t in data["trials"]
    ]
    fields = [
        "condition",
        "task_id",
        "trial",
        "reward",
        "success",
        "user_sim_error",
        "termination_reason",
        "failed_reward_components",
        "assistant_tool_errors",
        "record",
    ]
    with (run_dir / "trials.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# Failure evidence",
        "",
        "Generated from raw grader records. Components can overlap; these are observed",
        "failure signals, not a causal taxonomy. Tool errors include assistant-side calls only.",
        "",
    ]
    for condition, data in diagnostics["conditions"].items():
        lines += [
            f"## {condition}",
            "",
            f"Failed reward components: `{data['failed_component_counts']}`.",
            "",
            "| Task | Trial | Termination | Failed components | Tool errors | Evidence |",
            "|---|---:|---|---|---:|---|",
        ]
        for t in data["trials"]:
            if t["success"]:
                continue
            components = ", ".join(t["failed_reward_components"]) or "not available"
            lines.append(
                f"| {t['task_id']} | {t['trial']} | {t['termination_reason']} | "
                f"{components} | {t['assistant_tool_errors']} | [record]({t['record']}) |"
            )
        lines.append("")
    (run_dir / "failures.md").write_text("\n".join(lines))
    return diagnostics
