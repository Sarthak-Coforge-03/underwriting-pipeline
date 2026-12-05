# underwriting-pipeline

Mortgage insurance underwriting pipeline (Python 3.12, managed with [uv](https://docs.astral.sh/uv/)).

Development runs in Docker: tests, linting and builds run inside the `dev` container, which has your local code mounted at `/app`. Edits you make on your machine show up in the container straight away; no rebuild is needed for code changes.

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

The container sees `.env` through the code mount at `/app`; it is never copied into the image (`.dockerignore`). After editing `.env`, the next `exec` or `run` picks it up, with no rebuild needed.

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

## Adding or changing dependencies

The container installs exactly what is in `uv.lock`. To change dependencies:

```bash
uv add <package>                            # on your machine: updates pyproject.toml and uv.lock
docker compose --profile dev build          # rebuild the image with the new lock file
docker compose --profile dev up -d          # restart the container on the new image
```

## Cleaning up

```bash
# Stop the container and also delete the dev image
docker compose --profile dev down --rmi local

# Rebuild from scratch, ignoring Docker's layer cache
docker compose --profile dev build --no-cache
```

## Troubleshooting

- **`no service selected` or nothing starts**: the `dev` service only starts with `--profile dev` (or `COMPOSE_PROFILES=dev`).
- **A new dependency isn't found**: rebuild the image (see above). Code changes don't need a rebuild; dependency changes do.
- **`Cannot connect to the Docker daemon` / `500 Internal Server Error`**: Docker Desktop isn't running, or hasn't finished starting.
- **Plain `pytest` reports some tests as "deselected"**: that's by design. Tests marked `slow` call the real API, so plain `pytest` deselects them (`addopts` in `pyproject.toml`).
- **CI fails with "Required test coverage of 95% not reached"**: run `uv run pytest --cov` locally; the report lists each file with gaps and its missed line numbers. The threshold is `fail_under` in `pyproject.toml`.
- **Live tests fail with an authentication or connection error**: check `ANTHROPIC_FOUNDRY_BASE_URL` and `ANTHROPIC_FOUNDRY_API_KEY` in `.env`.
