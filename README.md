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

Settings are read from environment variables, then from a `.env` file in the repo root. Every setting has a default, so `.env` is optional. To change one:

```bash
cp .env.example .env   # then edit .env; it's git-ignored, never commit it
```

| Variable | Default | What it is |
|---|---|---|
| `CREDIT_REPORTS_DIR` | `data/mock/credit_reports` | Credit reports, one `<borrower_id>.json` each |
| `EMPLOYMENT_DIR` | `data/mock/employment` | Employment records, one `<borrower_id>.json` each |
| `VALUATIONS_DIR` | `data/mock/valuations` | Property valuations, one `<borrower_id>.json` each |
| `SUBMISSIONS_DIR` | `data/submissions` | Underwriter reports, one `<case_id>.txt` each |

A folder that doesn't exist stops the app at startup with an error naming the variable.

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
# Tests
docker compose --profile dev exec dev uv run pytest

# Lint
docker compose --profile dev exec dev uv run ruff check

# Formatting check (fails if any file would be reformatted)
docker compose --profile dev exec dev uv run ruff format --check

# Apply formatting
docker compose --profile dev exec dev uv run ruff format

# Run the app
docker compose --profile dev exec dev uv run underwriting-pipeline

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
