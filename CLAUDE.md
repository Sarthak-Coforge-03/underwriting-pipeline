# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

This repository is at its initial commit: it contains only a README and a Python `.gitignore`. There is no source code, build system, dependency manifest, linter config, or test suite yet, so there are no build/lint/test commands to run. Update this file once those exist.

## Context

- The project is a **mortgage insurance underwriting pipeline**, intended to be written in Python (inferred from the `.gitignore`).
- Design material lives **outside the repo**, in the parent directory:
  - `../pipeline-design.html` — "Mortgage insurance pipeline: design doc"
  - `../domain-comparison.html` — "Mortgage insurance underwriting: scope planner"

  Read these before making architectural decisions; they are the source of truth for intended structure until code exists.
