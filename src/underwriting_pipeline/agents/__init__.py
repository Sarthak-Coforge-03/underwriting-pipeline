"""The four pipeline agents, as plain functions: code before, one LLM call, code checks after.

Each takes only what it reads plus an injected LlmAdapter (and services), so it is
unit-testable without LangGraph.
"""
