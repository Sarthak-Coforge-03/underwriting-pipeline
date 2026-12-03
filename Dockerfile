# Dev image: Python 3.12 + uv, with the project's dependencies pre-installed.
# The source code is bind-mounted over /app by compose.yaml (dev profile).
FROM ghcr.io/astral-sh/uv:0.12.23-python3.12-bookworm-slim AS dev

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
