# underwriting-pipeline

Mortgage insurance underwriting pipeline (Python 3.12, managed with [uv](https://docs.astral.sh/uv/)).

Everything runs in Docker, through two separate compose services:

- **`dev`** (profile `dev`): tests, linting and builds. Your local code is mounted at `/app`, so edits on your machine show up in the container straight away; no rebuild is needed for code changes. Runs from here write `cases/` and `traces/` into your working folder.
- **`pipeline`** (profile `pipeline`): real runs. The code and input data are baked into a slim image (no tests, no bind mount), and case and trace records go to named Docker volumes. See [Real runs](#real-runs-pipeline-service).

## Prerequisites

- Docker Desktop (or Docker Engine) with Docker Compose v2, running.

Every command below uses `--profile dev`. To skip typing it, set it once in your shell:

```bash
export COMPOSE_PROFILES=dev
```

## Configuration

Settings are read from environment variables, then from a `.env` file in the repo root. The data folders and LLM choice have defaults; the Foundry endpoint and key don't, and are needed only for live runs (live tests and the real pipeline). To set them:

```bash
cp .env.example .env   # then edit .env; it's git-ignored, never commit it
```

| Variable | Default | What it is |
|---|---|---|
| `CREDIT_REPORTS_DIR` | `data/mock/credit_reports` | Credit reports, one `<borrower_id>.json` each |
| `EMPLOYMENT_DIR` | `data/mock/employment` | Employment records, one `<borrower_id>.json` each |
| `VALUATIONS_DIR` | `data/mock/valuations` | Property valuations, one `<borrower_id>.json` each |
| `SUBMISSIONS_DIR` | `data/submissions` | Underwriter reports, one `<case_id>.txt` each |
| `CASES_DIR` | `cases` | Output: finished case records, one `<case_id>.json` each; created if missing |
| `TRACES_DIR` | `traces` | Output: trace records, one `<case_id>.jsonl` each, plus OpenTelemetry spans in `otel.jsonl`; created if missing |
| `LLM_PROVIDER` | `anthropic_foundry` | Which LLM client to build (only `anthropic_foundry` for now) |
| `LLM_MODEL` | `claude-opus-5-5-fast` | Foundry deployment name; must have a price in `llm/pricing.py`, or startup fails |
| `ANTHROPIC_FOUNDRY_BASE_URL` | none | Foundry endpoint, `https://<resource>.services.ai.azure.com/anthropic` |
| `ANTHROPIC_FOUNDRY_API_KEY` | none | Foundry API key |
| `LANGSMITH_TRACING` | `false` | Send each case's graph run to LangSmith; needs `LANGSMITH_API_KEY` |
| `LANGSMITH_API_KEY` | none | LangSmith API key |
| `LANGSMITH_PROJECT` | `mi-underwriting` | LangSmith project the runs go to |
| `FAULT` | none | Failure demo: `stage:kind:always[@case_id]` makes that stage's LLM calls fail (`timeout`, `unavailable` or `rejected`), e.g. `risk_scoring:timeout:always@MI-003` |

An input folder that doesn't exist stops the app at startup with an error naming the variable; the output folders (`CASES_DIR`, `TRACES_DIR`) are created on the first run.

The `dev` container sees `.env` through the code mount at `/app`; the `pipeline` container gets its values as environment variables (`env_file` in `compose.yaml`). Neither copies it into an image (`.dockerignore`), and after editing `.env` the next `exec` or `run` picks it up, with no rebuild needed.

## Start and stop

```bash
# Build the dev image (first time, and after dependency changes)
docker compose --profile dev build

# Start the dev container in the background
docker compose --profile dev up -d

# Check it is running
docker compose --profile dev ps

# Stop and remove the container
docker compose --profile dev down
```

## Run things in the running container

```bash
# Tests (fast only: fakes, no network, free)
docker compose --profile dev exec dev uv run pytest

# Tests with a coverage report; fails below 95%, as CI does
docker compose --profile dev exec dev uv run pytest --cov

# Live tests: call Claude on Foundry, cost money, need the Foundry values in .env
docker compose --profile dev exec dev uv run pytest -m slow -v

# Lint
docker compose --profile dev exec dev uv run ruff check

# Formatting check (fails if any file would be reformatted)
docker compose --profile dev exec dev uv run ruff format --check

# Apply formatting
docker compose --profile dev exec dev uv run ruff format

# Run one case (calls Claude: costs money, needs the Foundry values in .env).
# Prints the trace table, writes MI-003.json to CASES_DIR and MI-003.jsonl to TRACES_DIR
docker compose --profile dev exec dev uv run underwriting-pipeline run MI-003

# Run every case in SUBMISSIONS_DIR (also billed), then print a cost and latency summary
docker compose --profile dev exec dev uv run underwriting-pipeline run-all

# Failure demo (billed): MI-003's risk scoring times out 3 times, so it escalates to a
# REFER set by code; the other cases run normally and the exit code is still 0
docker compose --profile dev exec -e FAULT=risk_scoring:timeout:always@MI-003 dev uv run underwriting-pipeline run-all

# Open a shell inside the container
docker compose --profile dev exec dev bash
```

## One-off runs (no `up` needed)

`run --rm` starts a fresh container, runs one command and removes the container afterwards:

```bash
docker compose --profile dev run --rm dev uv run pytest
```

## Real runs (pipeline service)

The `pipeline` service runs the CLI from a runtime image: the code is copied in at build time, so **rebuild after every code change**. Every run calls Claude, so it costs money and needs the Foundry values in `.env`. Case records and trace records go to two named volumes, `underwriting-cases` and `underwriting-traces`, which outlive the container and are separate from the `dev` container's `cases/` and `traces/` folders.

```bash
# Build the runtime image (first time, and after code or dependency changes)
docker compose --profile pipeline build pipeline

# Run every case, then print the cost and latency summary (the default command)
docker compose --profile pipeline run --rm pipeline

# Run one case: arguments after the service name go to the CLI
docker compose --profile pipeline run --rm pipeline run MI-003

# Failure demo: MI-003's risk scoring times out 3 times and escalates; exit code still 0.
# It overwrites MI-003's records in the volumes.
docker compose --profile pipeline run --rm -e FAULT=risk_scoring:timeout:always@MI-003 pipeline

# Read a saved record from a volume
docker compose --profile pipeline run --rm --entrypoint cat pipeline /app/cases/MI-003.json
docker compose --profile pipeline run --rm --entrypoint cat pipeline /app/traces/MI-003.jsonl

# List the volumes, or delete them to clear all saved runs
docker volume ls
docker volume rm underwriting-cases underwriting-traces
```

## Adding or changing dependencies

The container installs exactly what is in `uv.lock`. To change dependencies:

```bash
uv add <package>                            # on your machine: updates pyproject.toml and uv.lock
docker compose --profile dev build          # rebuild the image with the new lock file
docker compose --profile dev up -d          # restart the container on the new image
docker compose --profile pipeline build pipeline # rebuild the runtime image too
```

## Cleaning up

```bash
# Stop the container and also delete the dev image
docker compose --profile dev down --rmi local

# Rebuild from scratch, ignoring Docker's layer cache
docker compose --profile dev build --no-cache

# Delete the runtime image; its volumes stay until removed with `docker volume rm`
docker image rm underwriting-pipeline:runtime
```

## Troubleshooting

- **`no service selected` or nothing starts**: the `dev` service only starts with `--profile dev` (or `COMPOSE_PROFILES=dev`), and `pipeline` only with `--profile pipeline`.
- **A real run doesn't reflect a code change**: the `pipeline` image holds a copy of the code; rebuild it with `docker compose --profile pipeline build pipeline`.
- **`env file .env not found`** from the `pipeline` service: create `.env` from `.env.example` first (see Configuration).
- **A new dependency isn't found**: rebuild the image (see above). Code changes don't need a rebuild; dependency changes do.
- **`Cannot connect to the Docker daemon` / `500 Internal Server Error`**: Docker Desktop isn't running, or hasn't finished starting.
- **Plain `pytest` reports some tests as "deselected"**: that's by design. Tests marked `slow` call the real API, so plain `pytest` deselects them (`addopts` in `pyproject.toml`).
- **CI fails with "Required test coverage of 95% not reached"**: run `uv run pytest --cov` locally; the report lists each file with gaps and its missed line numbers. The threshold is `fail_under` in `pyproject.toml`.
- **Live tests fail with an authentication or connection error**: check `ANTHROPIC_FOUNDRY_BASE_URL` and `ANTHROPIC_FOUNDRY_API_KEY` in `.env`.
