# Portfolio delivery plan — 2026-10-24

Build on the completed, pre-registered mock experiment. This release completes a
bounded reliability case study; it does not claim the proposed retail/STRONG extension.
No additional paid requests or new model measurements are needed.

1. Add tested diagnostics over raw trial records: grader failure components, assistant
   tool errors, per-task trial outcomes, and recorded trace/cache coverage. Distinguish
   observed grader signals from inferred root causes. Export machine-readable and
   Markdown evidence with links to trials.
2. Correct cost reporting to disclose cache hit counts and rates; separate original
   call latency metadata from replay wall time. Add a per-task outcomes figure and
   retain generated metrics/figures/README tables from the same source records.
3. Add a strict archived-run audit command: expected trial IDs, condition identity,
   deterministic seeds, finite rewards, trace existence and simulation spans. Export
   SHA-256 hashes of raw manifest/records/traces so changes can be detected. Add tests
   for missing or mismatched evidence and a real-run audit.
4. Rewrite the README around the actual result and end-to-end reproduction. Add a
   concise technical case study, architecture/data-flow diagram, experiment limitations,
   troubleshooting, and an honest interview walkthrough. Mark future scope explicitly.
5. Regenerate all artifacts, inspect both figures, run lint, strict typing and the full
   test suite; audit the archived run, scan distributable files for secrets, and record
   exact validation. Keep original trial records and manifest unchanged.

Acceptance: a reviewer can understand the result in one minute, inspect an individual
failure, regenerate the report without credentials, and run a fresh experiment using
explicit prerequisites. No claims of production readiness, proven intervention benefit,
statistical equivalence, or independent I1 replication.

Delivered: all five work items completed. Validation: 66 tests, lint/format, strict mypy,
80-record archive audit, deterministic summary regeneration, reviewed failure examples,
visual figure inspection, credential-pattern scan and documentation file-link checks.
