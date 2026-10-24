**Table 1 — pass^k (%) with 95% bootstrap CI over tasks** (run `min-mock-qwen3-1.7b`)

| condition | pass^1 | pass^2 | pass^4 | tasks | trials (got/expected) |
|---|---|---|---|---|---|
| base | 65.0 [40.0, 87.5] | 53.3 [28.3, 80.0] | 40.0 [10.0, 70.0] | 10 | 40/40 |
| i1 | 65.0 [40.0, 87.5] | 53.3 [28.3, 80.0] | 40.0 [10.0, 70.0] | 10 | 40/40 |

Sensitivity (user-sim errors counted as failures): base pass^1 65.0 [40.0, 87.5], pass^2 53.3 [28.3, 80.0], pass^4 40.0 [10.0, 70.0]; i1 pass^1 65.0 [40.0, 87.5], pass^2 53.3 [28.3, 80.0], pass^4 40.0 [10.0, 70.0]

**Table 2 — resource use per trial (tasks weighted equally, 95% CI)**

| condition | agent LLM calls | agent prompt tok | agent completion tok | original agent LLM s | execution wall s | user-sim calls | I1 repairs (fixed) |
|---|---|---|---|---|---|---|---|
| base | 3.4 [2.5, 4.7] | 3112.7 [1980.6, 4898.9] | 121.1 [74.9, 197.5] | 3.4 [2.1, 5.5] | 9.1 [4.9, 13.5] | 3.2 [2.5, 3.9] | 0.0 [0.0, 0.0] (0.0 [0.0, 0.0]) |
| i1 | 3.4 [2.5, 4.7] | 3112.7 [1980.6, 4898.9] | 121.1 [74.9, 197.5] | 3.4 [2.1, 5.5] | 0.0 [0.0, 0.0] | 3.2 [2.5, 3.9] | 0.0 [0.0, 0.0] (0.0 [0.0, 0.0]) |

**Outcomes** — base: terminations {'user_stop': 39, 'too_many_errors': 1}, user-sim errors 0, agent crashes 0; i1: terminations {'user_stop': 39, 'too_many_errors': 1}, user-sim errors 0, agent crashes 0

**Cache replay and timing**

| condition | cached LLM calls | live LLM calls | unknown | missing traces |
|---|---:|---:|---:|---:|
| base | 44 | 219 | 0 | 0 |
| i1 | 263 | 0 | 0 | 0 |

Cache replay reuses original token and call-latency metadata. Execution wall time
includes cache effects and is not an inference-speed comparison. Resource counts
include replayed calls; they are not newly billed usage or dollar estimates.


**Paired vs base (i1)** — mean per-task success-rate difference +0.0 pp [+0.0, +0.0], tasks better/worse 0/0 of 10.
