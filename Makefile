.PHONY: check lint type test data report

check: lint type test

lint:
	uv run ruff check src tests scripts
	uv run ruff format --check src tests scripts

type:
	uv run mypy

test:
	uv run pytest -q

data:
	uv run python -c "from agentpass import data; data.fetch()"

# Regenerate every results/<run-id>/summary.json, tables, figures from committed records.
report:
	for d in results/*/; do uv run python scripts/make_report.py $$d --inject README.md; done
