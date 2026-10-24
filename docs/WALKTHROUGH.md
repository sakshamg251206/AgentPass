# Project walkthrough

## Explain it in one minute

“I built a reproducible evaluation harness for small tool-calling agents. Instead of
only asking whether an agent succeeds once, I measured pass^k: the chance that every
one of k attempts succeeds. I compared a local Qwen3-1.7B baseline with a schema validator
that permits one repair retry. On a small, pre-registered mock benchmark, repeated
success was lower than single-attempt success, and the guard made no difference because
it never activated. I then inspected failures and found why valid argument structure
is insufficient—and why benchmark grader semantics need inspection too.”

Use the generated report for numerical results; do not claim a general improvement,
production readiness or a novel intervention.

## What to show

1. Open the README: question, outcome matrix, generated metrics and scope.
2. Open `results/min-mock-qwen3-1.7b/failures.md` and follow a record link.
3. Explain an optional-argument DB mismatch and the literal communication check.
4. Run `make audit` and `make report` without credentials to demonstrate inspectability.
5. Open `tests/test_schema_repair.py`: explain repair budget and ephemeral feedback.
6. Open `tests/test_cache.py`: explain why a trial seed must be part of a request key.
7. Explain what evidence a second, larger experiment would need before making new claims.

## Decisions you should be able to defend

**Why not just accuracy?** The same average accuracy can hide tasks that always fail or
fail unpredictably. pass^k changes the question to repeated reliability. It is not pass@k.

**Why bootstrap tasks?** Tasks are the benchmark sampling unit. Pooling turns or trials
would ignore task difficulty and imply more independent evidence than the study has.

**Why cache across conditions?** Unchanged requests get identical responses. That reduces
uncontrolled variation in a paired comparison and makes resume/replay affordable.
It also means cached execution time is not fresh inference speed, and another run ID
alone does not create independent new model samples.

**Why didn't I1 help?** It checks structural validity. A wrong task identifier can still
be a valid string; omitted versus empty optional values can change database outcomes.
There were no repairs in the measured run, so this study does not estimate repair efficacy.

**Why retain awkward grader failures?** Changing the evaluator after seeing failures
would change the experiment. Keep original scores, explain grader sensitivity, and design
any alternative analysis separately.

**What did you verify?** Estimator agreement with tau2, scripted end-to-end execution,
repair/error cases, cache semantics, report edge cases, provenance checks and archived
record/trace integrity. Tests validate software behavior; they do not prove deployment safety.

**What would you improve next?** Capture full serving provenance before new runs,
register held-out tasks, choose an intervention that actually gets exercised, and separate
fresh-inference measurements from paired replay. Do not tune against the completed task set
and then present it as an unseen evaluation.

## Ownership and attribution

The benchmark/environment/grader are Sierra Research's tau2-bench. The model is Qwen,
served with llama.cpp/LocalServe; LiteLLM provides transport. AgentPass adds the experiment
orchestration, wrappers, caching/tracing integration, metrics verification, diagnostics,
integrity audit and reproducible result presentation.

This repository was developed with AI assistance. Review each module, run the tests,
and be ready to explain the choices above. In applications, describe the work you actually
understand and contributed to; avoid claims of sole unaided authorship or production impact.
