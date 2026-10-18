# Related work — Step 0 check (2026-10-18)

**Question.** Has anyone published an evaluation of cheap, inference-time, pass^k-improving
interventions (I1 schema repair, I2 policy guard, I3 tool-call voting) on τ-bench / τ²-bench
**with small (≤ 4B) models**?

**Method.** Web search (10 queries, listed at the bottom), then opening each candidate. This file
cites **only sources that were opened**. For each one, the "Opened" column says how much was
actually read: the full text, the HTML text up to a length limit, or only the arXiv abstract page.
If only the abstract was read, anything the abstract doesn't state is recorded as *unknown* and
not guessed. The search was not a systematic review: there was no database export and no
citation chasing. A missed paper is therefore possible.

## 1. Benchmark and metric

| Source | Opened | What it establishes for us |
|---|---|---|
| Yao et al., *τ-bench*, arXiv [2406.12045](https://arxiv.org/abs/2406.12045) | Full PDF text | Defines pass^k = E_task[ C(c,k) / C(n,k) ] and pass@k = 1 − E_task[ C(n−c,k) / C(n,k) ] (§3). "LM temperature is 0.0 for agent and 1.0 for user." "We do not test small models (7/13B) due to the difficulty of the benchmark." Retail: 115 tasks. gpt-4o FC pass^8 < 25% on retail. |
| Barres et al., *τ²-Bench*, arXiv [2506.07982](https://arxiv.org/abs/2506.07982) | Abstract page only | Dual-control telecom domain, user simulator coupled to environment tools. Results tables not read. |
| `sierra-research/tau2-bench` [README](https://github.com/sierra-research/tau2-bench) and [RELEASE_NOTES](https://raw.githubusercontent.com/sierra-research/tau2-bench/main/RELEASE_NOTES.md) | Raw markdown | Latest release is **1.0.1 (July 2026)**. It changes grading for **banking_knowledge only** ("All other domains are unaffected"; scores before and after "are not comparable on banking_knowledge"). The pre-fix tag is `pre-v1.0.1` (b51a6d6). Domains are `mock, airline, retail, telecom, banking_knowledge`. Install is `uv sync`, Python ≥3.12,<3.14. CLI flags are `--num-trials` and `--user-llm`. The README doesn't say where pass^k is computed in code; this is resolved in Step 2. |

## 2. Closest prior work, grouped by intervention

### I2 — policy guard before state-changing calls (crowded area)

| Source | Opened | Benchmark / models | Relation to I2 |
|---|---|---|---|
| Kang, Yu, Hwang, *PolicyGuard*, arXiv [2606.29225](https://arxiv.org/abs/2606.29225) | Full PDF text (abstract + §1–3 read closely) | τ²-bench **airline**. GPT-5.4, Claude Sonnet 4.6, Gemini 2.5 Pro. 4 trials, **Pass^4** | An LLM sub-agent intercepts every *mutating* tool call and returns PASS or BLOCK with a remediation message, leaving the environment untouched. This is essentially our I2 (LLM variant). Pass^4 gains +12.0 / +6.0 / +12.0 pp. It also compares against argument-level guards (ToolGuard-style). **Frontier models only.** |
| Kang, Yu, Hwang, *PolicyGuide*, arXiv [2608.19861](https://arxiv.org/abs/2608.19861) | HTML, first 100k of 147k chars | τ²-bench airline/retail/telecom. GPT-5.4, Sonnet 4.6, Gemini 2.5 Pro. n=4, Pass^k = C(c,k)/C(n,k) | Workflow-level guidance. In its Table 1 (GPT-5.4, Pass^4), the retail scores are **ReAct 0.60, PolicyGuard 0.36**, PolicyGuide 0.61: an action-level guard *lowered* retail Pass^4 there. No voting baseline. "No small or open models." |
| Uddin, Saeidi, Blanco, Baral, *LedgerAgent*, arXiv [2606.20529](https://arxiv.org/abs/2606.20529) | HTML (questions answered by fetch; not read end to end) | τ²-bench airline/retail/telecom + τ-Trait telehealth. GPT-5.2, GPT-4.1, Kimi K2.5, GLM-5, MiniMax-M2.5, Qwen3-30B. pass^1, pass^4 | A **deterministic, rule-based** gate over a typed state ledger blocks policy-violating calls with "no additional LLM calls". This is essentially our I2 (rule-based variant). The smallest listed model is 30B, and no ≤8B results were found. |
| Winston, Winston, Just, *Solver-aided verification of policy compliance*, arXiv [2603.20449](https://arxiv.org/abs/2603.20449) | Abstract page only | "TauBench". Models and pass^k unknown | Policies are compiled to SMT constraints. Z3 checks planned tool calls and blocks violations. Reports fewer violations "while maintaining overall task accuracy". |
| Ta, Zhu, Shayandeh, *Reinforced Agent*, arXiv [2604.27233](https://arxiv.org/abs/2604.27233) | Abstract page only | BFCL + τ²-Bench. Reviewers o3-mini / GPT-4o. Agent models unknown | A reviewer agent checks provisional tool calls before execution. +7.1% on τ²-Bench multi-turn. pass^k not mentioned. Introduces helpfulness/harmfulness of feedback, which would be a useful metric for I2 too. |

### I1 — schema validation + one repair retry (thin evidence on τ-bench)

| Source | Opened | Relation to I1 |
|---|---|---|
| Zhe et al., *Layered execution structures with reflective correction*, arXiv [2602.18968](https://arxiv.org/abs/2602.18968) | Abstract page only | Schema-aware local repair of tool calls without re-planning the whole trajectory. Benchmarks, models and retry budget are unknown from the abstract. |
| Mishra et al., *IRMA: Input reformulation on τ-bench*, arXiv [2508.20931](https://arxiv.org/abs/2508.20931) (EMNLP 2025 Findings) | Abstract page only | Not schema repair. It reformulates user input with rules and tool hints, reporting pass^5 +16.1 / +12.7 / +19.1 % vs ReAct / FC / Self-Reflection. A useful example of pass^k reporting. Models unknown. |

**No opened source evaluates JSON-Schema argument validation + repair as an isolated
intervention on τ-/τ²-bench.**

### I3 — voting / self-consistency (evidence predicts small gains)

| Source | Opened | Relation to I3 |
|---|---|---|
| Mehta, *When Agents Disagree With Themselves*, arXiv [2602.11619](https://arxiv.org/abs/2602.11619) | HTML | HotpotQA ReAct agent + SWE-bench Verified, not τ-bench. Majority vote over **final answers** (k=3) gains only ~0–2 pp in agentic settings, vs 5–17 pp for single-turn CoT. The paper says consistency "works far better as a *filter* than an *aggregator*." Its explanation is that early wrong actions lock in consistent-wrong trajectories. Our I3 votes **per action**, which is a different design, but this is a strong prior that I3 may not help. |

**No opened source evaluates per-action tool-call voting on τ-/τ²-bench.**

### Small models on τ-bench

| Source | Opened | What it says |
|---|---|---|
| Wu et al., *Tool Calling is Linearly Readable and Steerable*, arXiv [2605.07990](https://arxiv.org/abs/2605.07990) | HTML, first 100k of 146k chars | On τ-bench airline, "even 4B-parameter models only succeed 25% of the time". The models include Qwen3-4B/8B/14B and Gemma 3 4B/12B. Activation steering yields −30 to +10 pp across 4B–14B, which is model-dependent. The metric (pass^1 vs pass^k) is not stated in the part read. |

## 3. Answer to the Step-0 question

- **I2 is not novel as a mechanism.** Both an LLM verifier before mutating calls
  (PolicyGuard) and a deterministic rule gate (LedgerAgent, solver-aided) are published on
  τ²-bench with pass^4. All of them use frontier or ≥30B models.
- **I1 and I3 are not evaluated on τ-/τ²-bench in anything opened.** Indirect evidence
  (Mehta) suggests answer-level voting gives near-zero agentic gains.
- **No opened source reports pass^k for any of I1/I2/I3 with ≤4B models**, or compares the three
  under one harness with a fixed user simulator and paired per-task statistics. That is the gap,
  and it is an *empirical* gap rather than a methodological one.

## 4. Proposed change to the contribution statement

Current (spec §3): *"measured effect of cheap interventions on reliability for small local models."*

Proposed:

> A controlled, per-task-paired measurement of three inference-time agent wrappers — JSON-Schema
> argument repair (I1), a rule-based pre-mutation policy guard (I2, a small-model re-implementation
> of the guard idea in PolicyGuard / LedgerAgent), and per-action tool-call voting (I3) — on
> Qwen3-1.7B and Qwen3-4B served locally, on τ²-bench `mock` and a held-out `retail` subset, reporting
> pass^1/2/4 with bootstrap CIs and token/latency cost. Prior guard work evaluated frontier or
> ≥30B models; we found no published pass^k evaluation of these interventions at ≤4B scale.

Implications for the plan:

1. **Cite I2 as a baseline re-implementation, not a contribution.** The README should name
   PolicyGuard and LedgerAgent.
2. **I2 may hurt retail.** PolicyGuide's Table 1 shows PolicyGuard lowering GPT-5.4 retail Pass^4
   from 0.60 to 0.36. Pre-register "I2 lowers retail pass^4" as a possible outcome, and track
   **block rate** and **false-block rate**, following the harm metrics of Reinforced Agent.
3. **I3's prior is weak.** State a pre-registered expectation of small or no gain. Per-action
   voting is the one design not covered by Mehta.
4. **Floor-effect risk is real.** A ~25% base success rate for 4B on τ-bench airline (Wu et al.)
   implies pass^4 could be near 0 for 1.7B on retail. Check base pass^1 on a few tasks
   before committing the full STRONG budget, as spec §12 already asks.

## 5. Problems found in the spec

- **"Singh, NeurIPS 2026 workshop" (spec §12) could not be located.** A targeted search found the
  NeurIPS 2026 SLM-Agents workshop, but no Singh paper on floor effects. I will not cite it until
  you give a link. The floor-effect point can rest on Wu et al. above instead.
- **The v1.0.1 grading change affects `banking_knowledge` only.** We don't use that domain, but we
  will pin 1.0.1 and record it anyway.
- **τ-bench default temperatures are agent 0.0 and user 1.0** (τ-bench paper). If τ²-bench uses the same
  defaults, trial-to-trial variance comes mostly from the user simulator, so the user-sim model and
  temperature must be identical across conditions. They are recorded in every manifest. The τ²
  defaults will be verified from code in Step 1.
- **The retail task count differs between versions:** 115 in τ-bench, 114 per PolicyGuide's description of τ²-bench.
  Verify from the installed package in Step 1.

## Search queries used

1. tau-bench pass^k reliability small models intervention self-consistency voting
2. τ²-bench tau2-bench small language model Qwen3 pass^k evaluation arXiv
3. tool-calling agent policy guard schema validation repair tau-bench retail improvement
4. sierra-research tau2-bench releases v1.0.1 grading change banking_knowledge
5. majority voting tool calls agent tau-bench "pass^k" consistency sampling multiple actions
6. Singh NeurIPS 2026 workshop small models floor effect tau-bench agent reliability
7. "Qwen3-4B" tau2-bench OR τ²-bench retail airline pass
8. ToolGuard policy guard tau-bench airline tool-call guard generated from policy
9. small language models tool calling reliability inference-time interventions τ-bench open-weight 1B 4B 8B consistency
10. JSON schema validation tool call arguments retry repair small LLM agent evaluation benchmark multi-turn
