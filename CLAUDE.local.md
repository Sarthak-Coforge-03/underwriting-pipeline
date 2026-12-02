# CLAUDE.local.md — personal dev preferences (gitignored, not shared)

# Personal preferences

- NEVER run `git commit` (or amend, rebase, tag). I make every commit myself.
- Docstrings on every function, class, fixture and test created/added/modified: a new reader should understand what happens without reading the body, but keep them short.
  - The purpose is **at most 2 lines**: what it does and, if not obvious, why.
  - Functions/classes: after the purpose, `Args:` (each parameter: meaning, format, default) and `Returns:` (exact shape, e.g. dict keys for each outcome); `Raises:` / side effects only if there are any. One line per entry.
  - Tests and fixtures: the purpose only (max 2 lines): the behaviour and the key input/expected outcome, e.g. "Tenure doesn't round up: E100 hired 2020-06-15 has 4 years on 2025-06-14."
- Number of tests generated should be reasonable, do not go insane
- Never `git push`. I handle anything that involves `origin` (push, pull, fetch, remotes, PRs).
- Break work into small, logical commits, one concern each — same granularity as if you were committing, you just don't run `git commit`.
- Hand back after every commit-sized change: get it ready to commit (tests green, `git add` only the files for that one concern, nothing unrelated staged), suggest a commit message with no Claude attribution, then stop and wait for me before starting the next.
- After each change, recount how you did it so I can learn: the commands and tools used, what they generated, and why each piece exists
- Keep plans small: cover only the next step or two, in a few lines, not the whole feature.
- TDD: write the test first for logic the rubric grades (limits, brief-by, sorting fallback, checks, draft/review loop, approval, cost). Don't add tests for trivial glue or duplicate cases.
- Test style — readable first:
  - Follow Arrange → Act → Assert in that order, separated by blank lines. Do NOT add `# Arrange` / `# Act` / `# Assert` comments; the structure should be obvious from the code.
  - Atomic: one behaviour per test (several asserts are fine only if they describe that one behaviour). Split anything that checks two different things.
  - Independent: no shared mutable state, no reliance on test order; each test builds its own data (e.g. `tmp_path` fixtures).
  - Test data lives in code: JSON repository tests write it to `tmp_path` files via fixtures; services and MCP tests use in-memory repositories. Never read `data/`, no test-data folders, never assert by list position (`[0]`); look up by key.
  - Readable: name says the behaviour (`test_<what>_<condition>_<expected>`), detailed docstring (see Docstrings above), descriptive variable names for inputs and results, literal expected values in the assert rather than recomputing them.
- Never read, edit or print `.env` files. A hook blocks them anyway; `.env.example` is fine.
- Before calling a step done, compare it to the rubric in `plan.local.md` and tell me about any gap.
- Code style — enterprise readability (applies to all code). Goal: an engineer new to the repo understands any function on first read; readability beats brevity.
  - Write for a reviewer: explicit, step-by-step code over clever one-liners. Simple list comprehensions are fine; nested or condition-heavy ones become loops.
  - No `*`/`**` argument unpacking, and no unpacking a result into several names (`a, b = f()`); access each value by name (`result["role"]`).
  - One responsibility per function, short enough to read without scrolling. Extract a well-named helper instead of commenting a block.
  - No magic values: name them as constants (`MONITOR_REFRESH_YEARS = 3`, not a bare `3`).
  - Consistent return shapes (every result for the same outcome has the same keys).
  - Type hints on every function signature; detailed docstring on every function, class and test (see Docstrings above).
  - Comments explain *why*, not *what*; the names already say what.
- Naming (variable names, values and structure should help an engineer understand the code as soon as they read it):
  - Full, descriptive words, no abbreviations: `employee_id`, `issued_date`, `tenure_years` (not `eid`, `dt`). No single-letter names except trivial indices.
  - PEP 8 casing: `snake_case` functions/variables/modules, `PascalCase` classes, `UPPER_SNAKE_CASE` constants.
  - Functions are verbs: `get_employee_info`, `load_employees`. Booleans read as yes/no questions: `is_eligible`, `has_equipment`.
  - Units or kinds in names when not obvious: `tenure_years`, `refresh_interval_months`, `employees_file` (a path) vs `employees` (the data).
  - One name per concept everywhere, matching the data and requirements doc (`employee_id`, `role`, `item`, `request`, `reason`); never synonyms (`item`, not also `device` / `equipment_type`).
  - Collections plural (`employees`), single items singular (`employee`), dicts named for what they map (`employee_by_id`).
- Create and change files ONLY with the Write/Edit tools, never via Bash (no heredocs, `cat >`, `echo >>`, `sed -i`, `tee`, python scripts that write files). I review changes in the VS Code Claude diff, which only shows Write/Edit. Bash is for running things: tests, `uv add`, git, read-only inspection. Exception: files generated by a tool (e.g. `uv.lock` from `uv add`).

