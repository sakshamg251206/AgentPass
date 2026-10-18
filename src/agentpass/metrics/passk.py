"""Unbiased pass^k estimator (Yao et al. 2024, arXiv 2406.12045, §3) and a task bootstrap.

For one task run n times with c successes, the probability that k trials drawn without
replacement from those n are *all* successes is C(c, k) / C(n, k). This is unbiased for
p^k, where p is the task's true success probability. pass^k is that quantity averaged
over tasks. Note C(c, k) = 0 when c < k, so a task needs at least k successes to count.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import comb

import numpy as np


def pass_hat_k_task(n: int, c: int, k: int) -> float:
    """C(c, k) / C(n, k) for one task with c successes out of n trials."""
    if not 0 <= c <= n:
        raise ValueError(f"need 0 <= c <= n, got c={c}, n={n}")
    if not 1 <= k <= n:
        raise ValueError(f"need 1 <= k <= n, got k={k}, n={n}")
    return comb(c, k) / comb(n, k)


def pass_hat_k(counts: Mapping[str, tuple[int, int]], k: int) -> float:
    """Mean over tasks of C(c, k) / C(n, k). `counts` maps task_id -> (n, c)."""
    if not counts:
        raise ValueError("no tasks")
    return float(np.mean([pass_hat_k_task(n, c, k) for n, c in counts.values()]))


def bootstrap_ci(
    per_task: Sequence[float], n_boot: int = 10_000, alpha: float = 0.05, seed: int = 0
) -> tuple[float, float]:
    """Percentile CI for the mean of per-task scores, resampling tasks with replacement.

    Tasks are the unit of resampling because trials of the same task are not independent
    draws of "the benchmark" — the task-to-task spread dominates the uncertainty.
    """
    x = np.asarray(per_task, dtype=float)
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), size=(n_boot, len(x)))].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)
