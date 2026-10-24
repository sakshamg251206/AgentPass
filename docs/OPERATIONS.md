# Runbook

## Read the archived study

From the repository root:

```sh
uv sync --frozen --group dev
make data
make check
make audit
make report
```

Installation and the first benchmark-data download need internet access. The archived
report and audit do not call Groq or a local model. The audit verifies the sealed raw
manifest, simulations and traces; regenerate derived files freely.

Outputs under `results/min-mock-qwen3-1.7b/`:

| File | Purpose |
|---|---|
| `manifest.json` | Original settings, seeds, packages and benchmark-data fingerprints |
| `sims/<condition>/*.json` | Original complete simulation/grade records |
| `traces/<condition>/*.jsonl` | Original per-trial OTel spans |
| `raw_checksums.json` | SHA-256 inventory of the raw evidence, sealed after collection |
| `audit.json` | Latest integrity-check output |
| `summary.json`, `tables.md` | Derived metrics and uncertainty |
| `diagnostics.json`, `trials.csv`, `failures.md` | Derived trial outcomes and grader signals |
| `figures/*.png`, `figures/*.svg` | Reliability and task-outcome figures |

## Configure a fresh run

Run commands from the AgentPass root. Python activation is optional with `uv run`.
If a moved virtual environment produces a `VIRTUAL_ENV` warning, run `deactivate`
(or `unset VIRTUAL_ENV` when no deactivate function exists). Use the project environment,
not `uv run --active` against an old location.

Set a key in the same shell that starts the experiment:

```sh
export GROQ_API_KEY="YOUR_KEY"
```

The code reads the environment; it does not load `.env` automatically. Environment-provided keys are not serialized. Manifest generation also removes explicit
credential fields such as `api_key` and `Authorization` from nested argument dictionaries.
Keep secrets in the environment rather than URLs, prompts or arbitrary config fields. Raw synthetic transcripts
are retained; do not use this harness with private customer data without a retention policy.

The configured gateway URL is `http://127.0.0.1:8000/v1`, and `/v1/models` must advertise
`qwen3-1.7b-q8_0`. The model needs tool-call support and the Qwen chat template.

### Existing sibling LocalServe checkout

This workspace has LocalServe under `../LocalServer/localserve`. These are startup
instructions for the current workspace, not a portable prerequisite on that exact path.
Keep two additional terminals open.

Model-server terminal:

```sh
cd ../LocalServer/localserve
DYLD_LIBRARY_PATH="$PWD/.vendor/llama.cpp/build/bin" \
  ./.vendor/llama.cpp/build/bin/llama-server \
  -m models/qwen3-1.7b-Q8_0.gguf \
  --alias qwen3-1.7b-q8_0 -np 1 -c 8192 -ngl 99 \
  --jinja --host 127.0.0.1 --port 8080
```

Gateway terminal (start from the AgentPass directory):

```sh
cd ../LocalServer/localserve
env -u VIRTUAL_ENV LOCALSERVE_MAX_CONCURRENT=1 \
  uv run python -m localserve.gateway.app
```

The library-path setting handles an existing llama.cpp build moved with this workspace.
A freshly built server may not need it. Keep both services bound to loopback. Stop
services with Ctrl+C in their own terminals; do not terminate unrelated processes.

### Another machine

Use a local OpenAI-compatible server with the same model alias and URL. A compatible
`llama-server` can serve directly on port 8000 using the model flags above, without the
LocalServe proxy. Obtain/build the server and model separately; neither binary nor
weights are bundled in AgentPass. Check the chosen server's tool-template support.
Hardware/context/binary changes define a different measurement setup; use a new run ID.

## Execute and resume

```sh
uv run python scripts/run_experiment.py --run-id mock-replication-01 --check-only
uv run python scripts/run_experiment.py --run-id mock-replication-01
```

Readiness verifies key presence and model discovery, not key validity, provider quota
or successful tool generation. The fixed design is mock/base/I1/four trials; the CLI
rejects retail until a free judge and separate design are configured.

The simulator uses remote inference. Plan for free-tier limits and do not assume unlimited
requests. AgentPass retries transient failures up to eight attempts per request, honoring
`retry-after` when available. There is no inference concurrency in the experiment driver.

Repeat the command with the same run ID, source and settings to resume. Existing trial
records are skipped. New manifests reject changes to code/config fingerprints,
dependencies, data, exclusion rule or experiment settings. A legacy manifest without
source fingerprints cannot be safely resumed by the newer runner; use a new ID.

A new ID does **not** force fresh inference: the request cache is shared across runs.
To measure an independent fresh replication, use a separate cache directory through
`run_experiment.py --cache-dir PATH` for both conditions in that replication. Do not
clear the original cache or delete archived trial records. Sharing a cache between
base and I1 gives paired responses; it is not independent replication across conditions.

## Finish a new run

The experiment command generates reports. Then audit/seal the complete raw evidence:

```sh
uv run python scripts/audit_run.py results/mock-replication-01 --seal
```

Sealing creates a checksum inventory only if the audit passes. Subsequent audits compare
against that inventory and do not silently update it. Do not edit raw records to repair
scores. If a run is wrong, retain it with a documented issue and create another run ID.

To regenerate only the report:

```sh
uv run python scripts/make_report.py results/mock-replication-01
```

README injection requires matching `<!-- BEGIN run-id -->` / `<!-- END run-id -->` markers.
The archived run already has these markers in the README.

## Diagnose problems

| Symptom | Meaning and next step |
|---|---|
| `GROQ_API_KEY is missing` | Export the key in the shell running AgentPass |
| Gateway `ConnectError` | Start the model server and gateway; check the configured URL |
| Gateway model mismatch | Load the expected alias or create an explicit new model config |
| 401/authentication error | Fix the key; this is not retried as a transient error |
| 429/rate limits | Allow retries; if trials remain missing, resume later |
| `get_response_cost` pricing errors | Upstream cannot price the returned model name; trial execution can continue |
| `too_many_errors` | Recorded trial outcome, often repeated model/tool mistakes; inspect its JSON |
| Missing trial/report marked incomplete | The condition has not finished; inspect errors and resume unchanged |
| Cache-only miss | `--offline` needs existing exact request entries; it does not synthesize responses |
| Resume provenance mismatch | Use a new run ID; do not rewrite the old manifest |
| Audit checksum mismatch | Raw evidence changed after sealing; investigate before interpreting results |

`original agent LLM s` and token usage are cached-response metadata. `execution wall s`
includes replay. Neither column is a dollar charge or a controlled model-speed benchmark.
