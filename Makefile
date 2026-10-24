.PHONY: check lint type test data report audit

check: lint type test

lint:
	uv run python -m ruff check src tests scripts
	uv run python -m ruff format --check src tests scripts

type:
	uv run python -m mypy

test:
	uv run python -m pytest -q

data:
	uv run python -c "from agentpass import data; data.fetch()"

# Regenerate the completed study from archived records; no inference.
report:
	uv run python scripts/make_report.py results/min-mock-qwen3-1.7b --inject README.md

# Verify the completed study without API calls.
audit:
	uv run python scripts/audit_run.py results/min-mock-qwen3-1.7b
