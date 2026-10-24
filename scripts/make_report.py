"""results/<run-id>/ -> summary.json, tables.md, figures/. Optionally injects tables into docs.

  uv run python scripts/make_report.py results/<run-id> [--inject README.md docs/REPORT.md]

Docs contain `<!-- BEGIN <run-id> -->` ... `<!-- END <run-id> -->`; the text between the
markers is replaced by the generated tables, so no number in the docs is typed by hand.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from agentpass.diagnostics import write_diagnostics  # noqa: E402
from agentpass.report import summarize  # noqa: E402


def _fmt(cell: dict[str, Any], pct: bool = True) -> str:
    if cell["mean"] is None:
        return "—"
    m, (lo, hi) = cell["mean"], cell["ci95"]
    if pct:
        return f"{100 * m:.1f} [{100 * lo:.1f}, {100 * hi:.1f}]"
    return f"{m:.1f} [{lo:.1f}, {hi:.1f}]"


def tables(s: dict[str, Any]) -> str:
    conds = s["conditions"]
    ks = sorted({k for v in conds.values() for k in v["passk"]}, key=lambda k: int(k.split("^")[1]))
    lines = [
        f"**Table 1 — pass^k (%) with 95% bootstrap CI over tasks** (run `{s['run_id']}`)",
        "",
        "| condition | " + " | ".join(ks) + " | tasks | trials (got/expected) |",
        "|---|" + "---|" * (len(ks) + 2),
    ]
    for c, v in conds.items():
        lines.append(
            f"| {c} | "
            + " | ".join(_fmt(v["passk"].get(k, {"mean": None})) for k in ks)
            + f" | {v['n_tasks']} | {v['n_records']}/{v['expected_records']} |"
        )
    lines += [
        "",
        "Sensitivity (user-sim errors counted as failures): "
        + "; ".join(
            f"{c} "
            + ", ".join(
                f"{k} {_fmt(v['passk_usersim_as_failure'].get(k, {'mean': None}))}" for k in ks
            )
            for c, v in conds.items()
        ),
        "",
    ]
    lines += [
        "**Table 2 — resource use per trial (tasks weighted equally, 95% CI)**",
        "",
        "| condition | agent LLM calls | agent prompt tok | agent completion tok "
        "| original agent LLM s | execution wall s | user-sim calls | I1 repairs (fixed) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c, v in conds.items():
        k = v["cost_per_task"]
        lines.append(
            f"| {c} | {_fmt(k['agent_llm_calls'], False)} | {_fmt(k['agent_prompt_tokens'], False)}"
            f" | {_fmt(k['agent_completion_tokens'], False)}"
            f" | {_fmt(k['agent_llm_seconds'], False)}"
            f" | {_fmt(k['wall_seconds'], False)} | {_fmt(k['user_llm_calls'], False)}"
            f" | {_fmt(k['i1_repairs'], False)} ({_fmt(k['i1_repaired'], False)}) |"
        )
    lines += [
        "",
        "**Outcomes** — "
        + "; ".join(
            f"{c}: terminations {v['terminations']}, user-sim errors {v['user_sim_errors'] or 0}, "
            f"agent crashes {v['agent_crashes']}"
            for c, v in conds.items()
        ),
    ]
    lines += [
        "",
        "**Cache replay and timing**",
        "",
        "| condition | cached LLM calls | live LLM calls | unknown | missing traces |",
        "|---|---:|---:|---:|---:|",
    ]
    for c, v in conds.items():
        a = v["trace_accounting"]
        lines.append(
            f"| {c} | {a['cache_hits']} | {a['live_calls']} | "
            f"{a['unknown_cache_status']} | {a['missing_traces']} |"
        )
    lines += [
        "",
        "Cache replay reuses original token and call-latency metadata. Execution wall time",
        "includes cache effects and is not an inference-speed comparison. Resource counts",
        "include replayed calls; they are not newly billed usage or dollar estimates.",
        "",
    ]
    for c, p in s.get("paired_vs_base", {}).items():
        if p["mean_diff_success_rate"] is None:
            lines.append(f"\n**Paired vs base ({c})** — no shared eligible tasks.")
            continue
        lines.append(
            f"\n**Paired vs base ({c})** — mean per-task success-rate difference "
            f"{100 * p['mean_diff_success_rate']:+.1f} pp [{100 * p['ci95'][0]:+.1f}, "
            f"{100 * p['ci95'][1]:+.1f}], tasks better/worse {p['tasks_better']}/{p['tasks_worse']}"
            f" of {p['n_tasks']}."
        )
    if not s.get("complete", True):
        lines += ["", "**INCOMPLETE — missing trials; estimates are provisional.**"]
        for c, v in conds.items():
            lines += [f"- {c}: {r['task_id']} / trial {r['trial']}" for r in v["missing_trials"]]
    return "\n".join(lines) + "\n"


def figure1(s: dict[str, Any], out: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.2))
    fig.set_facecolor("#fafbfe")
    ax.set_facecolor("#fafbfe")
    for index, (c, v) in enumerate(s["conditions"].items()):
        pts = [
            (int(k.split("^")[1]), d) for k, d in v["passk_curve"].items() if d["mean"] is not None
        ]
        ks = [k for k, _ in pts]
        m = [d["mean"] for _, d in pts]
        err = [
            [d["mean"] - d["ci95"][0] for _, d in pts],
            [d["ci95"][1] - d["mean"] for _, d in pts],
        ]
        ax.errorbar(
            ks,
            m,
            yerr=err,
            marker="o" if index == 0 else "x",
            markersize=8 if index == 0 else 6,
            markerfacecolor="none",
            linestyle="--" if index == 0 else ":",
            color="#32485f" if index == 0 else "#217d79",
            capsize=3,
            label=c,
        )
    ax.set(xlabel="k", ylabel="pass^k", ylim=(0, 1), title=f"Reliability decay — {s['run_id']}")
    ax.set_xticks(
        sorted({int(k.split("^")[1]) for v in s["conditions"].values() for k in v["passk_curve"]})
    )
    ax.legend()
    ax.text(
        0.02,
        0.025,
        "Curves overlap where aggregate scores match",
        transform=ax.transAxes,
        fontsize=8,
        color="#56657a",
    )
    fig.tight_layout()
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=180)
    fig.savefig(out.with_suffix(".svg"))
    plt.close(fig)


def figure2(diagnostics: dict[str, Any], out: Path) -> None:
    """Plot every saved trial outcome; show exclusions and missing trials explicitly."""
    import numpy as np
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    conditions = diagnostics["conditions"]
    fig, axes = plt.subplots(
        1, max(1, len(conditions)), figsize=(12, 5.5), squeeze=False, sharey=True
    )
    colors = ["#e7ebf2", "#e4b25b", "#c95159", "#217d79"]
    codes = {"missing": 0, "excluded": 1, "failure": 2, "success": 3}
    symbols = {"missing": "?", "excluded": "E", "failure": "F", "success": "S"}
    all_tasks = sorted({t for data in conditions.values() for t in data["tasks"]})
    for ax, (condition, data) in zip(axes[0], conditions.items(), strict=True):
        n_trials = max((len(t["outcomes"]) for t in data["tasks"].values()), default=1)
        outcomes = [
            data["tasks"].get(task, {"outcomes": ["missing"] * n_trials})["outcomes"]
            for task in all_tasks
        ]
        if not outcomes:
            ax.set_axis_off()
            continue
        matrix = np.array([[codes[x] for x in row] for row in outcomes])
        ax.imshow(matrix, cmap=ListedColormap(colors), vmin=0, vmax=3, aspect="auto")
        for row, values in enumerate(outcomes):
            for col, outcome in enumerate(values):
                ax.text(
                    col,
                    row,
                    symbols[outcome],
                    ha="center",
                    va="center",
                    color="white" if codes[outcome] >= 2 else "#222222",
                    fontsize=10,
                )
        ax.set(title=condition, xlabel="Trial (zero-indexed)")
        ax.set_xticks(range(n_trials))
        ax.set_yticks(range(len(all_tasks)), labels=all_tasks)
        ax.tick_params(axis="both", length=0)
        ax.spines[:].set_visible(False)
    fig.suptitle("Task-level reliability · every trial, including failures", fontsize=14)
    fig.legend(
        handles=[Patch(color=colors[codes[x]], label=x.title()) for x in codes],
        loc="lower center",
        ncol=4,
        frameon=False,
    )
    fig.tight_layout(rect=(0, 0.07, 1, 0.95))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=180)
    fig.savefig(out.with_suffix(".svg"))
    plt.close(fig)


def inject(doc: Path, run_id: str, text: str) -> None:
    src = doc.read_text()
    pat = re.compile(
        rf"(<!-- BEGIN {re.escape(run_id)} -->\n).*?(<!-- END {re.escape(run_id)} -->)", re.S
    )
    if not pat.search(src):
        raise SystemExit(f"{doc}: markers for {run_id} not found")
    doc.write_text(pat.sub(lambda m: m.group(1) + text + m.group(2), src))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--inject", nargs="*", type=Path, default=[])
    a = ap.parse_args()
    s = summarize(a.run_dir)
    (a.run_dir / "summary.json").write_text(json.dumps(s, indent=2, allow_nan=False))
    t = tables(s)
    (a.run_dir / "tables.md").write_text(t)
    figure1(s, a.run_dir / "figures" / "fig1_passk_curve.png")
    diagnostics = write_diagnostics(a.run_dir)
    figure2(diagnostics, a.run_dir / "figures" / "fig2_task_outcomes.png")
    for doc in a.inject:
        inject(doc, s["run_id"], t)
    print(t)


if __name__ == "__main__":
    main()
