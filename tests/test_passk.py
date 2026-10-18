from itertools import combinations

import pandas as pd
import pytest
from tau2.metrics.agent_metrics import get_tasks_pass_hat_k
from tau2.metrics.agent_metrics import pass_hat_k as tau2_pass_hat_k

from agentpass.metrics.passk import bootstrap_ci, pass_hat_k, pass_hat_k_task


def test_all_success_is_one() -> None:  # c = n
    assert pass_hat_k_task(4, 4, 1) == pass_hat_k_task(4, 4, 4) == 1.0


def test_no_success_is_zero() -> None:  # c = 0
    assert pass_hat_k_task(4, 0, 1) == pass_hat_k_task(4, 0, 4) == 0.0


def test_c_equals_k() -> None:  # exactly one k-subset is all-success: 1 / C(n, k)
    assert pass_hat_k_task(4, 2, 2) == pytest.approx(1 / 6)
    assert pass_hat_k_task(5, 3, 3) == pytest.approx(1 / 10)


def test_n4_k2_by_enumeration() -> None:
    # n=4, k=2: C(n,k)=6 pairs. c=3 -> 3 all-success pairs -> 0.5. c=1 -> 0.
    assert pass_hat_k_task(4, 3, 2) == pytest.approx(0.5)
    assert pass_hat_k_task(4, 1, 2) == 0.0
    trials = [1, 1, 1, 0]
    pairs = list(combinations(trials, 2))
    assert pass_hat_k_task(4, 3, 2) == pytest.approx(sum(all(p) for p in pairs) / len(pairs))


def test_k1_is_mean_success_rate() -> None:
    counts = {"a": (4, 1), "b": (4, 4), "c": (4, 0)}
    assert pass_hat_k(counts, 1) == pytest.approx((0.25 + 1 + 0) / 3)


def test_rejects_bad_inputs() -> None:
    with pytest.raises(ValueError):
        pass_hat_k_task(4, 5, 1)
    with pytest.raises(ValueError):
        pass_hat_k_task(3, 1, 4)
    with pytest.raises(ValueError):
        pass_hat_k({}, 1)


def test_equals_tau2_function_on_full_grid() -> None:
    for n in range(1, 9):
        for c in range(n + 1):
            for k in range(1, n + 1):
                assert pass_hat_k_task(n, c, k) == tau2_pass_hat_k(n, c, k)


class _FakeResults:
    """Minimal object with the `to_df()` tau2's get_metrics_df reads."""

    def __init__(self, df: pd.DataFrame) -> None:
        self._df = df

    def to_df(self) -> pd.DataFrame:
        return self._df.copy()


def test_equals_tau2_aggregate_on_fixture() -> None:
    succ = {"t1": [1, 1, 1, 1], "t2": [1, 0, 1, 0], "t3": [0, 0, 0, 0], "t4": [1, 1, 1, 0]}
    rows = [
        {
            "task_id": t,
            "reward": float(r),
            "termination_reason": "user_stop",
            "info_num_trials": 4,
            "task_num_agent_actions": 1,
            "task_num_user_actions": 0,
            "task_num_actions": 1,
        }
        for t, rs in succ.items()
        for r in rs
    ]
    theirs = get_tasks_pass_hat_k(_FakeResults(pd.DataFrame(rows)))
    counts = {t: (len(rs), sum(rs)) for t, rs in succ.items()}
    for k in range(1, 5):
        assert pass_hat_k(counts, k) == pytest.approx(theirs[f"pass^{k}"].mean())


def test_bootstrap_ci_brackets_mean_and_is_seeded() -> None:
    x = [0.0, 0.25, 1.0, 1.0, 0.5, 0.0]
    lo, hi = bootstrap_ci(x, seed=1)
    assert lo <= sum(x) / len(x) <= hi
    assert (lo, hi) == bootstrap_ci(x, seed=1)
    assert bootstrap_ci([0.5] * 5) == (0.5, 0.5)
