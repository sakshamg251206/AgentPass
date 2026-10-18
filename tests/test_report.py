import json
from pathlib import Path

import pytest

from agentpass.report import passk_table, summarize, task_counts


def _rec(task: str, trial: int, reward: float | None, term: str = "user_stop") -> dict[str, object]:
    return {
        "task_id": task,
        "trial": trial,
        "reward": reward,
        "termination_reason": term,
        "wall_s": 1.0,
        "simulation": {"messages": [{"role": "user", "content": "hi"}]},
    }


def _write_run(root: Path, recs: dict[str, list[dict[str, object]]]) -> Path:
    for cond, rs in recs.items():
        d = root / "sims" / cond
        d.mkdir(parents=True)
        for r in rs:
            (d / f"{r['task_id']}__t{r['trial']}.json").write_text(json.dumps(r))
    m = {
        "conditions": {
            c: {
                "num_trials": 4,
                "task_ids": ["a", "b"],
                "agent_llm": "x",
                "user_llm": "y",
                "agent_temperature": 0.0,
                "user_temperature": 1.0,
                "trial_seeds": [1, 2, 3, 4],
                "git_commit": "abc",
            }
            for c in recs
        }
    }
    (root / "manifest.json").write_text(json.dumps(m))
    return root


def test_user_sim_errors_excluded_in_primary_counted_in_sensitivity() -> None:
    recs = [_rec("a", i, 1.0) for i in range(3)] + [_rec("a", 3, None, "user_sim_exception")]
    assert task_counts(recs, exclude_user_errors=True) == {"a": (3, 3)}
    assert task_counts(recs, exclude_user_errors=False) == {"a": (4, 3)}
    # with n'=3 the task is dropped for k=4 rather than silently padded
    assert passk_table({"a": (3, 3)}, [4])["pass^4"]["n_tasks"] == 0


def test_summary_on_fixture(tmp_path: Path) -> None:
    base = [_rec("a", i, r) for i, r in enumerate([1, 1, 1, 1])] + [
        _rec("b", i, r) for i, r in enumerate([1, 0, 0, 0])
    ]
    i1 = [_rec("a", i, 1.0) for i in range(4)] + [
        _rec("b", i, r) for i, r in enumerate([1, 1, 0, 0])
    ]
    s = summarize(_write_run(tmp_path, {"base": base, "i1": i1}))
    b = s["conditions"]["base"]["passk"]
    assert b["pass^1"]["mean"] == pytest.approx((1 + 0.25) / 2)
    assert b["pass^4"]["mean"] == pytest.approx(0.5)
    assert s["conditions"]["i1"]["passk"]["pass^2"]["mean"] == pytest.approx((1 + 1 / 6) / 2)
    p = s["paired_vs_base"]["i1"]
    assert p["mean_diff_success_rate"] == pytest.approx(0.125)
    assert (p["tasks_better"], p["tasks_worse"]) == (1, 0)
    assert s["conditions"]["base"]["n_records"] == s["conditions"]["base"]["expected_records"] == 8
