# Dev image: Python 3.12 + uv, with the project's dependencies pre-installed.
# The source code is bind-mounted over /app by compose.yaml (dev profile).
FROM ghcr.io/astral-sh/uv:0.12.23-python3.12-trixie-slim AS dev

# The venv lives outside /app so the bind mount doesn't hide it, and so the
# Linux venv never clashes with the host's macOS .venv.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_FROZEN=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Dependencies first, in their own layer, so code edits don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --no-install-project

# Then the project itself, so the image also works without the bind mount.
COPY README.md ./
COPY src ./src
COPY tests ./tests
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync

CMD ["bash"]


# Runtime image for real runs (compose.yaml, pipeline profile): runtime dependencies,
# the code and the input data only; no tests, pytest or ruff, and no bind mount.
FROM ghcr.io/astral-sh/uv:0.12.23-python3.12-trixie-slim AS runtime

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_FROZEN=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --no-dev

# Input reports and mock records, so the image runs without the repo.
COPY data ./data

# Run as a non-root user. The output folders exist in the image, owned by that user,
# so a named volume mounted over them starts with the same owner and is writable.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/cases /app/traces \
    && chown app:app /app/cases /app/traces
USER app

# Arguments after the service name go straight to the CLI, e.g. `run MI-003`.
ENTRYPOINT ["underwriting-pipeline"]
CMD ["run-all"]
