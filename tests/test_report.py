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


def test_summary_lists_missing_trials_and_empty_conditions(tmp_path: Path) -> None:
    root = _write_run(tmp_path, {"base": [_rec("a", 0, 1.0)], "i1": []})
    s = summarize(root)
    assert s["complete"] is False
    b = s["conditions"]["base"]
    assert len(b["missing_trials"]) == 7
    assert {"task_id": "b", "trial": 3} in b["missing_trials"]
    empty = s["conditions"]["i1"]
    assert empty["passk"]["pass^1"]["mean"] is None
    assert empty["cost_per_task"]["agent_llm_calls"]["mean"] is None
    assert s["paired_vs_base"]["i1"]["mean_diff_success_rate"] is None
    json.dumps(s, allow_nan=False)


def test_manifest_condition_without_sims_directory_is_reported(tmp_path: Path) -> None:
    root = _write_run(tmp_path, {"base": []})
    (root / "sims" / "base").rmdir()
    (root / "sims").rmdir()
    s = summarize(root)
    assert s["conditions"]["base"]["n_records"] == 0
    assert len(s["conditions"]["base"]["missing_trials"]) == 8


def test_unexpected_trial_is_rejected(tmp_path: Path) -> None:
    root = _write_run(tmp_path, {"base": [_rec("a", 4, 1.0)]})
    with pytest.raises(ValueError, match="Unexpected trial"):
        summarize(root)


def test_empty_report_renders_tables_and_figure(tmp_path: Path) -> None:
    from scripts.make_report import figure1, tables

    s = summarize(_write_run(tmp_path, {"base": [], "i1": []}))
    text = tables(s)
    assert "INCOMPLETE" in text
    assert "a / trial 0" in text
    assert "nan" not in text.lower()
    image = tmp_path / "figure.png"
    figure1(s, image)
    assert image.stat().st_size > 100


def test_trace_cache_accounting_separates_replay_from_live_calls(tmp_path: Path) -> None:
    from agentpass.report import trace_costs

    spans = [
        {"name": "agent.turn", "span_id": "a", "parent_id": None, "attributes": {}},
        {
            "name": "llm.call",
            "span_id": "b",
            "parent_id": "a",
            "attributes": {"llm.cache_hit": True, "llm.latency_s": 7.0},
        },
        {
            "name": "llm.call",
            "span_id": "c",
            "parent_id": None,
            "attributes": {"llm.cache_hit": False, "llm.latency_s": 2.0},
        },
    ]
    trace = tmp_path / "trace.jsonl"
    trace.write_text("\n".join(json.dumps(s) for s in spans))
    costs = trace_costs(trace)
    assert costs["llm_cache_hits"] == 1
    assert costs["llm_live_calls"] == 1
    assert costs["agent_llm_seconds"] == 7.0
    assert costs["live_llm_seconds"] == 2.0
