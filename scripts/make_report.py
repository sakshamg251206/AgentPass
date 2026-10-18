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
    ks = list(next(iter(conds.values()))["passk"])
    lines = [
        f"**Table 1 — pass^k (%) with 95% bootstrap CI over tasks** (run `{s['run_id']}`)",
        "",
        "| condition | " + " | ".join(ks) + " | tasks | trials (got/expected) |",
        "|---|" + "---|" * (len(ks) + 2),
    ]
    for c, v in conds.items():
        lines.append(
            f"| {c} | "
            + " | ".join(_fmt(v["passk"][k]) for k in ks)
            + f" | {v['n_tasks']} | {v['n_records']}/{v['expected_records']} |"
        )
    lines += [
        "",
        "Sensitivity (user-sim errors counted as failures): "
        + "; ".join(
            f"{c} " + ", ".join(f"{k} {_fmt(v['passk_usersim_as_failure'][k])}" for k in ks)
            for c, v in conds.items()
        ),
        "",
    ]
    lines += [
        "**Table 2 — cost per task (mean over tasks, 95% CI)**",
        "",
        "| condition | agent LLM calls | agent prompt tok | agent completion tok "
        "| agent LLM s | wall s | user-sim calls | I1 repairs (fixed) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c, v in conds.items():
        k = v["cost_per_task"]
        lines.append(
            f"| {c} | {_fmt(k['agent_llm_calls'], False)} | {_fmt(k['agent_prompt_tokens'], False)}"
            f" | {_fmt(k['agent_completion_tokens'], False)}"
            f" | {_fmt(k['agent_llm_seconds'], False)}"
            f" | {_fmt(k['wall_seconds'], False)} | {_fmt(k['user_llm_calls'], False)}"
            f" | {k['i1_repairs']['mean']:.2f} ({k['i1_repaired']['mean']:.2f}) |"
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
    for c, p in s.get("paired_vs_base", {}).items():
        lines.append(
            f"\n**Paired vs base ({c})** — mean per-task success-rate difference "
            f"{100 * p['mean_diff_success_rate']:+.1f} pp [{100 * p['ci95'][0]:+.1f}, "
            f"{100 * p['ci95'][1]:+.1f}], tasks better/worse {p['tasks_better']}/{p['tasks_worse']}"
            f" of {p['n_tasks']}."
        )
    return "\n".join(lines) + "\n"


def figure1(s: dict[str, Any], out: Path) -> None:
    fig, ax = plt.subplots(figsize=(5, 3.5))
    for c, v in s["conditions"].items():
        pts = [
            (int(k.split("^")[1]), d) for k, d in v["passk_curve"].items() if d["mean"] is not None
        ]
        ks = [k for k, _ in pts]
        m = [d["mean"] for _, d in pts]
        err = [
            [d["mean"] - d["ci95"][0] for _, d in pts],
            [d["ci95"][1] - d["mean"] for _, d in pts],
        ]
        ax.errorbar(ks, m, yerr=err, marker="o", capsize=3, label=c)
    ax.set(xlabel="k", ylabel="pass^k", ylim=(0, 1), title=f"Reliability decay — {s['run_id']}")
    ax.set_xticks(ks)
    ax.legend()
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)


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
    (a.run_dir / "summary.json").write_text(json.dumps(s, indent=2))
    t = tables(s)
    (a.run_dir / "tables.md").write_text(t)
    figure1(s, a.run_dir / "figures" / "fig1_passk_curve.png")
    for doc in a.inject:
        inject(doc, s["run_id"], t)
    print(t)


if __name__ == "__main__":
    main()
