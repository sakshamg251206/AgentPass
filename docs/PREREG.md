# Pre-registration — MINIMUM scope (mock, base vs I1)

Committed before any real (non-fake) run. Changes after the first run are listed at the
bottom with a reason, never silently edited.

## Fixed design
- Benchmark: tau2-bench v1.0.1 (commit `fc0055dc`), domain `mock`, all 10 tasks.
- Trials: k = 4 per task per condition. Seeds: tau2's own scheme (`random.seed(300)`, then
  one `randint(0, 1e6)` per trial), identical for every condition.
- Agent: tau2 `LLMAgent` system prompt, unchanged. Temperature 0.0 (τ-bench and τ² default).
  Qwen3 non-thinking mode (`enable_thinking: false`).
- User simulator: one fixed model for all conditions, temperature 1.0 (the τ-bench paper's
  user temperature; τ²'s default is 0.0, but then the user is near-deterministic, and with a
  temperature-0 agent the four trials would be close to identical, so pass^k would carry
  almost no information beyond pass^1).
- max_steps 200, max_errors 10 (tau2 defaults).
- Conditions: `base` (tau2 LLMAgent + tracing) and `i1` (JSON-Schema validation + exactly
  one repair retry; repair prompt version 1 in `src/agentpass/agents/schema_repair.py`).

## Outcome classification
- reward == 1 (± 1e-6) is success (tau2's `is_successful`).
- Agent crash (unparseable tool JSON, empty message, context overflow, any non-transient
  exception inside the agent turn) = failure, reward 0. Never excluded.
- Transient API errors (rate limit, connection, timeout, 5xx) after 8 attempts = infra; the
  trial is not written and is re-run on resume. Any still missing at report time are listed.
- User-sim errors: rule v1 in `src/agentpass/usersim_rule.py` (U1 exception, U2 tau2
  `user_error`, U3 stop token in the first user message). Primary analysis excludes them;
  sensitivity analysis counts them as failures. Both reported.

## Hypotheses (MINIMUM)
- H1: base pass^k decreases with k (pass^4 < pass^1).
- H2: I1 ≥ base on pass^1 and pass^4. Expected to matter only if base produces
  schema-invalid calls; if base has ~0 invalid calls, I1 cannot help and we report that.
- Analysis: pass^1/2/4 with 95% percentile bootstrap CIs over tasks (10,000 resamples,
  seed 0). With 10 tasks the CIs will be wide; no significance claim is made in MINIMUM.

## Changes after the first run
(none yet)


## Post-run reporting additions — 2026-10-24

After the completed mock run, added descriptive failure inventories, per-trial CSV,
cache accounting, task-outcome figures and archive integrity checks. These are post hoc
engineering/reporting additions; no rewards, exclusions, seeds, hypotheses or primary
metric definitions were changed. Grader limitations are discussed in `CASE_STUDY.md`.
New-run source fingerprints were added after collection and do not retroactively
identify the dirty source tree used by the archived experiment.
