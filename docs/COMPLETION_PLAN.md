# AgentPass MINIMUM completion plan — 2026-10-24

Goal: finish the existing pre-registered mock/base/I1 workflow, without expanding the
research question or inventing model results. Python 3.12, uv, pinned tau2 and current
free/local model configuration remain the architecture.

1. Repair moved-environment checks by invoking tools as Python modules. Run all existing checks.
2. Test and fix report handling for no records, no shared eligible tasks, and missing
   conditions/trials. List missing task/trial pairs from the manifest; never silently
   present an incomplete run as complete. Preserve the pre-registered exclusion rule.
3. Test and protect manifest resumes against changed experiment parameters. Preserve
   the original provenance on compatible resumes.
4. Add a single experiment command: validate inputs, check credentials and gateway,
   run base then I1 sequentially, generate artifacts, and return a failing exit status
   for incomplete runs. Provide a check-only mode with actionable errors and no inference.
5. Exercise runner-to-report offline using deterministic LLM responses, run the full
   checks, and document exact commands and remaining external requirements.

Validation: regression tests first for reporting and manifest safety; command-line
help/check checks; full pytest, ruff and strict mypy. No paid requests, no fabricated
scientific results, no changes to the benchmark or pre-registration.
