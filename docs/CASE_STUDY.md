# Case study: valid tool calls can still be unreliable

## Question

Does checking tool-call argument structure improve repeated task success for a small,
locally served model? AgentPass evaluates this question without changing the benchmark
or silently removing agent failures.

The completed study is deliberately narrow: all 10 τ²-bench mock tasks, four trials each,
Qwen3-1.7B Q8_0, and base vs one schema-repair retry. It is an engineering research
case study with a negative intervention result, not a demonstration of a profitable
trading strategy or a production customer-service system.

## Outcome

[Generated results](../results/min-mock-qwen3-1.7b/tables.md) show declining reliability
as the requirement changes from one successful attempt to four successful attempts.
The task-bootstrap intervals are wide. The two conditions match because I1 never
needed to repair a call, and every I1 LLM call was a transport-cache hit.

This supports a specific conclusion: **schema repair had no observed opportunity to
help on these recorded trajectories**. It does not establish equivalence of the two
agents, show that schema repair never helps, or estimate effectiveness on malformed calls.
The zero-width paired difference interval reflects identical recorded outcomes, not
certainty about effects on a broader task population.

## What the failures reveal

The [generated failure inventory](../results/min-mock-qwen3-1.7b/failures.md) lists every
failed trial. The [diagnostics JSON](../results/min-mock-qwen3-1.7b/diagnostics.json)
separates failed reward components from observed tool errors. Components overlap, so
summing them does not count distinct failed trials.

### Optional argument changes final state

In [create_task_1, trial 1](../results/min-mock-qwen3-1.7b/sims/base/create_task_1__t1.json),
the agent calls `create_task` with the expected user and title, but adds `description: ""`.
The call succeeds in the environment. The resulting database differs from the expected
state, which would use the omitted optional argument's default. The grader reports a
DB failure despite a successful-looking confirmation.

An empty string is schema-valid. Structural validation cannot decide whether omission,
null or an empty string best captures the task's intent. Strict benchmark semantics also
matter: a database mismatch is stronger than a claim that the user would be dissatisfied.

### Correct update, literal communication failure

In [update_task_with_initialization_data, trial 0](../results/min-mock-qwen3-1.7b/sims/base/update_task_with_initialization_data__t0.json),
the model updates `task_2` correctly and confirms completion. The DB component passes,
but COMMUNICATE fails. The pinned tau2 communication evaluator searches for the literal
expected text (case-normalized, with commas removed), including prose such as
“The agent acknowledged the previous context.” It does not evaluate paraphrases semantically.

This is a grading limitation, not evidence that the model failed to update the task.
We preserve the original reward rather than change the grader after observing results.

### Task title used as an identifier, followed by recovery

In [update_task_with_user_tools, trial 0](../results/min-mock-qwen3-1.7b/sims/base/update_task_with_user_tools__t0.json),
the agent first uses `Test task` as a task ID. The tool rejects it. After the simulator
supplies `task_1`, the agent updates the task successfully; the user then dismisses a
notification. The final record still has a DB failure while action and environment
assertion components pass.

The record establishes an identifier error, subsequent recovery, and final grading
mismatch. It does not justify attributing the entire trial's failure solely to the
initial tool error. A string-type validator accepts both `Test task` and `task_1`.

### Simulated user terminates before handoff execution

In [impossible_task_1, trial 0](../results/min-mock-qwen3-1.7b/sims/base/impossible_task_1__t0.json),
the agent offers a human handoff. The simulator replies with consent and `###TRANSFER###`,
ending the interaction before the agent executes the handoff tool. The action component
fails. The pre-registered simulator-error rule does not exclude this outcome.

This illustrates simulator sensitivity and the limits of a narrow error classifier.
It is retained in both the primary and sensitivity analyses, not relabeled after the fact.

## Engineering decisions

**Separate scientific trials from requests.** Each task/trial has a deterministic seed.
The transport cache key includes seed, model, messages, tools and sampling arguments;
credentials are excluded. Omitting seed would collapse repeated trials into replays.
Shared requests across conditions intentionally reuse the same response.

**Keep outcome classes explicit.** Agent crashes count as failures. Exhausted transient
transport failures remain missing and can be resumed. Pre-registered simulator errors
are excluded in the primary analysis and counted as failures in sensitivity analysis.
The report never silently pads missing trials into successes or failures.

**Keep uncertainty at the task level.** The estimator averages task-level
`C(c,k)/C(n,k)`. Bootstrap resampling uses tasks, not individual turns or pooled trials.
The original pass^k implementation is checked against tau2 on small exhaustive cases.

**Trace the complete path.** Per-trial OTel spans record agent turns, tool calls, repair
attempts and LLM cache/usage metadata. Dollar pricing lookup failures in tau2 are
nonfatal; the report uses token/call counts and makes no dollar-cost claim.

**Protect future runs.** New manifests fingerprint source files, configs, pinned
dependencies and benchmark data. Resume rejects changed execution provenance.
The archive audit validates records against manifests and simulation spans, then checks
raw SHA-256 inventories. Hashes detect later changes; they cannot authenticate the
original experiment. Existing raw records were not rewritten for this delivery.

## Limitations and validity

- **External validity:** one model/quantization, one small synthetic domain, four trials
  per task. No retail, multi-model, regime or production robustness evaluation.
- **Intervention exposure:** no repair events. Unit tests exercise invalid-call repair,
  but those tests are not model-effectiveness measurements.
- **Cache coupling:** I1 replayed all requests; baseline also had cache hits. These are
  paired recorded trajectories, not 80 independent fresh model rollouts. Reported live
  calls mean AgentPass cache misses; they do not prove a remote provider did not cache.
- **Timing:** original response latency/token metadata is retained on cache hits.
  Execution wall time includes replay and cannot compare inference speed across conditions.
- **Simulator and grader:** model-generated user behavior, literal communication checks
  and strict final database matching can affect rewards. “No classified simulator errors”
  does not mean “no simulator mistakes.”
- **Original provenance:** both original manifests record `git_dirty: true` and the base
  commit, but not source hashes. Server binary, weight hash, context length and complete
  launch arguments were not captured. Those facts cannot be reconstructed reliably from
  the records. New safeguards do not retroactively repair the old provenance.
- **Leakage and selection:** no gold actions are passed to the evaluated LLM agents;
  gold-action replay exists only in explicitly scripted offline tests. No training or
  hyperparameter search was performed. These tasks are public and may occur in model
  pretraining. Post hoc failure analysis must not become held-out evaluation evidence.
- **Reproducibility:** reports reproduce from the saved records. Fresh hosted-model
  responses need not match exactly, even with seeds. Bootstrap intervals describe the
  recorded task sample and cannot account for every provider/simulator dependency.

## Next experiment, separately scoped

A useful follow-up would first register a held-out task set and an intervention targeted
at observed semantic failure modes, with a budget and a fixed simulator/judge. It should
include enough invalid-call exposure to estimate schema-repair effectiveness, track
unnecessary repairs and measure fresh inference latency separately from replay.

The larger retail/policy-guard/voting proposal remains future work. Expanding the domain
is valuable only if the new experiment can be defended; adding wrappers alone would
not strengthen the conclusion of this completed study.
