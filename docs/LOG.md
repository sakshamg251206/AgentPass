# Log — what was run, what failed, what changed

## 2026-10-18

**Step 0 (related work).** `docs/RELATED_WORK.md`. I2 (pre-mutation policy guard) is already
published on τ²-bench with pass^4 (PolicyGuard, LedgerAgent), frontier/≥30B models only. No
opened source evaluates I1 or I3 on τ-/τ²-bench, or any of the three at ≤4B. The "Singh,
NeurIPS 2026 workshop" citation in the spec could not be found and is not used.

**Environment found.** M2, 8 GB RAM. `LocalServer/` contained only a vendored llama.cpp
clone; the LocalServe gateway is being built by a parallel session (`localserver-40`). Agreed
protocol: AgentPass sends **no** requests to `:8000` until that session reports a free
window, so its latency benchmarks are not distorted (one 8 GB machine). `GROQ_API_KEY`
not set in this environment.

**Step 1 (benchmark).** tau2-bench pinned to v1.0.1 = commit `fc0055dc4e0a316c3f83133267fbd6faaa770992`
(git dependency in `pyproject.toml`). Data downloaded at run time from the same commit
(`src/agentpass/data.py`), with sha256 + row counts recorded in every manifest; mock has 10
tasks, retail 114 (train 74 / test 40). The v1.0.1 grading change affects `banking_knowledge`
only; we don't use that domain. Offline run of `mock` with a scripted gold-action agent and a
scripted user: 7/10 tasks reward 1.0, 3 tasks 0.0, the latter needing message history or user
tool calls the fakes do not perform (`tests/test_e2e_mock.py`). Negative control: a silent agent
gets 0.0 on `create_task_1`.

**Findings from reading tau2's code that changed the plan:**
1. τ²'s default temperatures are agent 0.0 / user 0.0 (`tau2/config.py`), unlike τ-bench's
   0.0 / 1.0. The user is set to 1.0 (pre-registered, reason in `docs/PREREG.md`).
2. The spec's cache key (model, temperature, prompt sha256) would make every trial replay
   trial 1's responses, forcing pass^k = pass^1. The key includes the per-trial `seed`
   (tau2 sets it per trial) and all sampling kwargs. Tested in `tests/test_cache.py`.
3. tau2's metrics silently drop `infrastructure_error` simulations, and an agent that emits
   unparseable tool-call JSON raises out of `run_single_task`. Our runner classifies explicitly:
   agent crash = failure (never dropped), transient API error = re-run on resume,
   user-sim error = pre-registered rule.
4. Retail grading uses an LLM judge for NL assertions on 40/114 tasks, defaulting to gpt-4.1
   (paid). STRONG scope must set the judge to a free model; this changes absolute retail
   scores vs the public leaderboard and will be stated.
5. tau2's generated tool schemas mark Optional params as `type: string, default: null` and do
   not set `additionalProperties: false`; I1 validates against a tightened copy
   (`strict_schema`), tested.

**User simulator change.** Spec: Groq `llama-3.3-70b-versatile`. Groq's deprecations page lists
its shutdown on 2026-08-16, and Groq names `openai/gpt-oss-120b` as the replacement, so that is
the fixed user simulator (`configs/models.yaml`), with `reasoning_effort: low` to save free-tier
tokens. Groq's rate-limits page lists 30 RPM / 1K RPD / 8K TPM / 200K TPD for gpt-oss-120b
(the page does not clearly say whether that is the free or developer plan). The token-per-day
limit, not compute, is the binding constraint on how many trials can run per day.

**Agent model change.** Spec: Qwen3-4B for MINIMUM. LocalServe's current scope serves only
Qwen3-1.7B (Q8_0 / Q5_K_M / Q4_K_M); 4B is its next scope. MINIMUM therefore runs on
**Qwen3-1.7B Q8_0** (LocalServe's recommendation); 4B is added when served.

**Steps 2–3.** pass^k estimator matches tau2's `pass_hat_k` exactly for every (n, c, k) with
n ≤ 8, and tau2's `get_tasks_pass_hat_k` on a fixture. Disk cache, OTel JSONL tracing, base
agent (tau2 `LLMAgent` unchanged + tracing), I1 (schema validation + exactly one repair
retry, ephemeral) — all tested offline with fakes.

**Step 4: not yet run.** Blocked on (a) the gateway being free and (b) a Groq API key.


## 2026-10-24

Reviewed Claude's commits and handoff. Existing code implements MINIMUM infrastructure;
no real-model trials or scientific conclusions exist. Preserved the recorded free/local-only
constraint and current pre-registration.

Found stale `.venv/bin` interpreter paths after the repository moved from
`Desktop/AgentPass` to `Desktop/PROJECTS/AgentPass`. Existing 38 tests passed via
`uv run python -m pytest`; Makefile now invokes tools as modules to avoid stale launchers.

Added `scripts/run_experiment.py` to check requirements, run base and I1 sequentially
with the registered 4 trials/all mock tasks, and generate report artifacts. Added check-only
mode before data fetch/inference; CLI help now works without downloading benchmark data.
Reject invalid run IDs/trial counts and unsupported retail experiments rather than
accidentally using the paid default judge. The check verifies key presence, not validity/quota.

Regression tests reproduced empty-run NaNs, missing-trial omissions, and metadata
replacement on resume. Fixed reporting to cover all manifest conditions, list missing
trials, reject unexpected/duplicate trial identities and handle empty comparisons.
Manifest resumes now reject changed parameters and retain original provenance.
Added an offline integration test through both agents, actual mock environment/grader,
runner, cache, traces, manifest and generated JSON/Markdown/PNG report.

Live preflight: `GROQ_API_KEY` is missing. No process was listening on TCP port 8000
at inspection. No model inference or paid requests were made. Real results remain pending.

Validation: `make check` passed: ruff lint/format, strict mypy (32 source files),
49 pytest tests. One upstream `audioop` deprecation warning remains in tau2's voice
module (unused by these text experiments). `git diff --check` passed.

## Portfolio delivery — 2026-10-24

The real mock experiment completed: base 40/40 and I1 40/40 trial records, with no
classified simulator errors or agent crashes. Generated pass^1/2/4 are 0.65 / 0.5333 /
0.40 for both conditions. Trace audit shows baseline 44 cache hits / 219 misses and I1
263 hits / zero misses; no repairs. Cache misses mean AgentPass transport misses, not
proof of uncached inference within the provider. Raw manifest/records/traces remain
unchanged and are sealed in `raw_checksums.json`.

Added diagnostics JSON, trial CSV, linked failure inventory, task-outcome PNG/SVG,
cache-aware resource reporting, strict archive audit and SHA-256 inventory. New
manifests record source/config/lockfile fingerprints and reject incompatible resumes;
legacy provenance is explicitly limited. Added separate replication cache selection.
Manifest generation removes known credential fields from nested argument dictionaries.

Inspected evaluator behavior and four concrete failure records. COMMUNICATE uses
literal substring matching; correct task updates can still fail that check. DB,
ACTION and COMMUNICATE signals are descriptive and can overlap, not an automatic
causal failure taxonomy. No grades, exclusion rules or hypotheses were changed.

Rewrote README; added CASE_STUDY, OPERATIONS and WALKTHROUGH. Marked retail/guards/voting
as unimplemented future work rather than capabilities. Added archived audit/report
steps to CI configuration. No remote CI execution, publication or new inference was
performed during delivery.

Independent read-only review found three issues (resume provenance, seed derivation,
malformed audit evidence); each received regression tests and fixes. Reviewer then
confirmed no remaining blockers and checked cited case-study records. Also addressed
its credential-sanitization observation. Secret-pattern scan of shareable code/docs/
configs/results found no matching Groq/OpenAI project keys; local documentation file
links passed validation. Both generated figures were visually inspected.

Final validation: `make check` passed lint/format, strict mypy (37 source files), and
66 tests. `make audit` passed all 80 records and raw checksum comparison. `make report`
regenerated outputs; recomputed summary matched saved JSON exactly. Upstream tau2
still emits one Python `audioop` deprecation warning. Original dirty-run source,
server binary/weight fingerprints and complete serving launch configuration cannot be
recovered from this archive and are disclosed in the case study.
