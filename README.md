# AgentPass

<img src="assets/agentpass-hero.svg" alt="AgentPass: reliability beyond a single successful run. Small-model evaluation with seeded trials, pass^k metrics and inspectable evidence." width="100%">

<p align="center">
  <a href="docs/CASE_STUDY.md">Case Study</a> ·
  <a href="results/min-mock-qwen3-1.7b/tables.md">Results</a> ·
  <a href="results/min-mock-qwen3-1.7b/failures.md">Failure Evidence</a> ·
  <a href="docs/OPERATIONS.md">Runbook</a>
</p>

<p align="center">
  I study how reliably small language-model agents use tools across repeated attempts,<br>
  comparing a local baseline with schema validation and a bounded repair retry.<br>
  <sub>ML systems · reproducible experiments · uncertainty-aware evaluation</sub>
</p>

<p align="center">
  <code>Python 3.12</code> · <code>Qwen3-1.7B</code> · <code>τ²-bench</code> ·
  <code>JSON Schema</code> · <code>OpenTelemetry</code> · <code>pytest</code>
</p>

## The result

**65% single-attempt success; 40% of tasks succeeded in all four recorded attempts.**
Schema repair made no observed difference because it never activated. The study shows
why valid tool arguments alone do not establish correct task execution—and why grader
behavior needs scrutiny alongside model behavior.

![Every task and trial, including failures](results/min-mock-qwen3-1.7b/figures/fig2_task_outcomes.png)

This is a completed, scoped case study with saved evidence and reproducible reports.
It does not establish production readiness or general intervention effectiveness.
The figures and full tables below are generated from the archived run.

## What is complete

The scoped mock-domain study is complete: 10 tasks, four seeded trials per condition,
base vs schema repair (I1), with 80 saved trial records and their traces. The repository
includes a resumable runner, transport cache, tested pass^k estimator, task bootstrap,
error classification, generated reports, failure diagnostics and an offline integrity audit.

The engineering contribution is the complete measurement pipeline and inspectable
failure analysis. Schema validation is an established technique; this project does not
claim a new algorithm. Retail, policy guards and voting are proposed extensions, not
implemented capabilities or missing requirements of this completed study.

## Measured results

Generated from the archived raw records; brackets contain 95% task-bootstrap intervals.

<details>
<summary><strong>Expand reliability, resource use and cache-accounting tables</strong></summary>


<!-- BEGIN min-mock-qwen3-1.7b -->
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
<!-- END min-mock-qwen3-1.7b -->

</details>

![Reliability across repeated trials](results/min-mock-qwen3-1.7b/figures/fig1_passk_curve.png)

The identical scores are a useful negative result, not evidence of statistical equivalence.
I1 reused cached baseline responses and triggered no repairs. Its execution wall time
cannot establish a speedup. The database, action and communication checks identify
where grading failed; they do not automatically establish why the agent failed.

## Method and interpretation

- **Benchmark:** unmodified τ²-bench mock environment and grader, pinned to v1.0.1
  (`fc0055dc4e0a316c3f83133267fbd6faaa770992`).
- **Agent:** tau2 `LLMAgent`, Qwen3-1.7B Q8_0 through a local OpenAI-compatible server,
  temperature 0, non-thinking mode requested.
- **User simulator:** Groq `openai/gpt-oss-120b`, temperature 1, fixed across conditions.
- **I1:** validate tool names/arguments against a tightened JSON Schema; on invalid
  output, allow exactly one repair attempt before execution. No access to gold actions.
- **Statistics:** pass^1/2/4 with 10,000 task-bootstrap resamples, seed 0. The task is
  the resampling unit; four trials of one task are not four distinct benchmark tasks.
- **Protocol:** [pre-registration](docs/PREREG.md), [historical related-work notes](docs/RELATED_WORK.md).

For a task with `c` successes in `n` trials:

```text
pass^k(task) = C(c, k) / C(n, k)
benchmark pass^k = mean of eligible task scores
```

This estimates the probability that **all k attempts succeed**, assuming trials represent
independent draws from the same task process. It is different from pass@k (at least one
success). Seeds differ between trials and match across conditions. The shared cache
pairs unchanged requests across conditions; it does not provide independent I1 replication.
Provider determinism and independence are assumptions, not guarantees enforced by seeds.

## Reproduce without API credentials

Python **3.12**, [uv](https://docs.astral.sh/uv/), and network access for the initial
locked installation/data download:

```sh
uv sync --frozen --group dev
make data
make check
make audit
make report
```

After installation and data setup, tests, archived-run audit and report regeneration
need no model server or API key. `make check` includes a scripted transport integration
test through both agent wrappers, the real environment/grader and report generation.

The audit checks trial coverage, identities, recorded seeds and seed derivation,
finite rewards, simulation spans and sealed raw-file hashes. It detects changes after
sealing; it does not prove the truth of the original experiment or evaluator semantics.
See [provenance limitations](docs/CASE_STUDY.md#limitations-and-validity).

## Run a new experiment

Start the local model server/gateway using the [runbook](docs/OPERATIONS.md), then set
`GROQ_API_KEY` in your shell. Keys are not loaded automatically from `.env` files.
Use a **new run ID** for new measurements:

```sh
uv run python scripts/run_experiment.py --run-id mock-replication-01 --check-only \
  --cache-dir .cache/mock-replication-01
uv run python scripts/run_experiment.py --run-id mock-replication-01 \
  --cache-dir .cache/mock-replication-01
```

The command runs base then I1 sequentially and creates the reports. Repeat the same
command to resume interrupted runs without changing their settings or source files.
New manifests fingerprint source/configs/dependencies/data; incompatible resumes are
rejected. The older archived run predates source fingerprints and is preserved as-is:
regenerate its reports, rather than append new trials under its ID.

Readiness checks verify key presence and model discovery, not Groq authentication or
quota. Inference uses a local agent and a remote simulator; free-tier capacity is not
guaranteed. Authentication/configuration errors stop immediately. Transient errors are
retried; incomplete experiments exit nonzero and show missing trial identities.

## Architecture

```mermaid
flowchart LR
    Config[Config + seeds] --> Runner[Resumable trial runner]
    Runner --> Agent[Base or schema-repair agent]
    Runner --> User[Fixed user simulator]
    Agent --> Cache[Seed-aware transport cache]
    User --> Cache
    Cache --> Models[Local Qwen / Groq simulator]
    Agent <--> Env[tau2 environment]
    User <--> Env
    Env --> Grader[Unmodified tau2 grader]
    Grader --> Records[JSON trial records]
    Runner --> Traces[OTel JSONL traces]
    Records --> Report[Metrics + diagnostics + figures]
    Traces --> Report
    Records --> Audit[Archive integrity audit]
    Traces --> Audit
```

| Component | Responsibility |
|---|---|
| `src/agentpass/runner.py` | Seeds, trial execution, resume and error outcomes |
| `src/agentpass/agents/` | Baseline wrapper and one-retry schema repair |
| `src/agentpass/llm/cache.py` | Request fingerprints, disk cache and transient retries |
| `src/agentpass/metrics/passk.py` | Combinatorial estimator and task bootstrap |
| `src/agentpass/report.py` | Aggregation, comparisons and cache accounting |
| `src/agentpass/diagnostics.py` | Grader signals, CSV and linked failure inventory |
| `src/agentpass/audit.py` | Raw evidence validation and checksum verification |

## Evidence and limitations

The archive includes [trial-level CSV](results/min-mock-qwen3-1.7b/trials.csv),
[diagnostics JSON](results/min-mock-qwen3-1.7b/diagnostics.json),
[audit output](results/min-mock-qwen3-1.7b/audit.json), original simulation transcripts,
and per-trial traces. Figures are exported as PNG and SVG.

Only 10 mock tasks were evaluated. Some grader checks are literal string matching or
strict database comparisons, so failure is not synonymous with an unhelpful response.
User behavior is model-generated; the exclusion rule catches specified simulator errors,
not every semantic mistake. The run used uncommitted code and did not record a server
binary/weight hash or context configuration. The case study documents these limits.

There is no training or model selection on these outcomes. Failure analysis is post hoc;
any guard designed from these failures needs a newly registered, held-out evaluation.
Broader-domain robustness and production performance remain unmeasured.

For a short explanation you can defend in an interview, see
[the project walkthrough](docs/WALKTHROUGH.md). Upstream benchmark/model/data licenses
continue to apply; downloaded data and weights are excluded from version control.


---

<p align="center">
  <a href="https://github.com/sakshamg251206">Saksham Garg</a> ·
  <a href="https://portfolio-two-delta-mjayivrs90.vercel.app/">Portfolio</a> ·
  <a href="https://www.linkedin.com/in/saksham-garg-997560319/">LinkedIn</a>
  <br><sub>Research. Quantify. Build. Ship.</sub>
</p>
