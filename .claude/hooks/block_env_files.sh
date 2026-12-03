#!/usr/bin/env bash
# PreToolUse hook: deny any tool call that touches .env or .env.<variant>
# (e.g. .env.local), because they hold secrets. .env.example is allowed: it's
# committed and only holds placeholders.

ALLOWED_ENV_FILE=".env.example"

hook_input="$(cat)"

# Every field that can name a file: paths for file tools, patterns for
# Glob/Grep, and the whole command line for Bash.
inspected_text="$(echo "$hook_input" | jq -r '
    .tool_input
    | [.file_path, .notebook_path, .path, .pattern, .glob, .command]
    | map(select(. != null))
    | join("\n")
')"

# A ".env" name at a word boundary, with optional ".suffix" parts:
# matches .env, /repo/.env, .env.local, .env.example; skips .venv, os.environ, .envrc.
env_file_names="$(echo "$inspected_text" | perl -ne 'print "$1\n" while /(?<![\w.])(\.env(?:\.[\w-]+)*)(?![\w-])/g')"

for env_file_name in $env_file_names; do
    if [ "$env_file_name" != "$ALLOWED_ENV_FILE" ]; then
        jq -n --arg name "$env_file_name" '{
            hookSpecificOutput: {
                hookEventName: "PreToolUse",
                permissionDecision: "deny",
                permissionDecisionReason: ("Blocked: \($name) may hold secrets and is off-limits. Use .env.example for the variable names.")
            }
        }'
        exit 0
    fi
done

exit 0
