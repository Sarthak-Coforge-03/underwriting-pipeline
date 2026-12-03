#!/usr/bin/env bash
# Stop hook: run ruff lint, ruff format check and pytest inside the dev
# container when Claude finishes a turn.
# On failure, exit 2 so the output is sent back to Claude to fix before stopping.

PYTEST_NO_TESTS_COLLECTED=5
EXIT_BLOCK_STOP=2

hook_input="$(cat)"

# If Claude is already continuing because of this hook, don't block again,
# otherwise a check that can't be fixed would loop forever.
is_stop_hook_active="$(echo "$hook_input" | jq -r '.stop_hook_active // false')"
if [ "$is_stop_hook_active" = "true" ]; then
    exit 0
fi

cd "$CLAUDE_PROJECT_DIR" || exit 0

# Run one command in a fresh dev container. -T: the hook has no terminal.
run_in_dev_container() {
    docker compose --profile dev run --rm -T dev "$@"
}

if ! docker info >/dev/null 2>&1; then
    echo "Docker isn't reachable, so the checks couldn't run. Start Docker Desktop and try again." >&2
    exit "$EXIT_BLOCK_STOP"
fi

has_failures=false

ruff_output="$(run_in_dev_container uv run ruff check 2>&1)"
ruff_exit_code=$?
if [ "$ruff_exit_code" -ne 0 ]; then
    has_failures=true
    echo "ruff check failed:" >&2
    echo "$ruff_output" >&2
fi

ruff_format_output="$(run_in_dev_container uv run ruff format --check 2>&1)"
ruff_format_exit_code=$?
if [ "$ruff_format_exit_code" -ne 0 ]; then
    has_failures=true
    echo "ruff format --check failed (run 'uv run ruff format' to fix):" >&2
    echo "$ruff_format_output" >&2
fi

pytest_output="$(run_in_dev_container uv run pytest -q 2>&1)"
pytest_exit_code=$?
# Exit 5 means no tests were collected; that's not a failure.
if [ "$pytest_exit_code" -ne 0 ] && [ "$pytest_exit_code" -ne "$PYTEST_NO_TESTS_COLLECTED" ]; then
    has_failures=true
    echo "pytest failed:" >&2
    echo "$pytest_output" >&2
fi

if [ "$has_failures" = "true" ]; then
    exit "$EXIT_BLOCK_STOP"
fi

exit 0
