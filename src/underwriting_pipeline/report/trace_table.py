"""A plain-text table of a case's trace records, narrow enough for a terminal screenshot."""

import json

from pydantic import JsonValue

from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.report.attempt_totals import sum_attempts
from underwriting_pipeline.report.text_table import (
    TOTAL_LABEL,
    format_cost,
    format_table,
)

# Columns in display order, each header with its width in characters.
COLUMN_WIDTH_BY_HEADER = {
    "STAGE": 14,
    "ATTEMPT": 7,
    "OUTCOME": 16,
    "DURATION_MS": 11,
    "MODEL": 22,
    "IN_TOKENS": 9,
    "OUT_TOKENS": 10,
    "COST_USD": 8,
    "INPUT": 42,
    "OUTPUT": 42,
}
SUMMARY_MAX_CHARACTERS = 40
TRUNCATION_MARK = "…"


def format_trace_table(attempts: list[AttemptRecord]) -> str:
    """Lay out one row per agent step, then a row totalling duration, tokens and cost.

    The full input and output are in traces/<case_id>.jsonl; the table shows the start of each.

    Args:
        attempts: the case's trace records, in the order they ran.

    Returns:
        The table as one string: a header, a rule, one row per attempt, a rule, the TOTAL row.
    """
    rows = []
    for attempt in attempts:
        rows.append(_build_attempt_cells(attempt))
    total_row = _build_total_cells(attempts)
    return format_table(COLUMN_WIDTH_BY_HEADER, rows, [total_row])


def _build_attempt_cells(attempt: AttemptRecord) -> list[str]:
    """Turn one trace record into its row's cells, in COLUMN_WIDTH_BY_HEADER order.

    Args:
        attempt: one agent attempt's trace record.

    Returns:
        Ten strings: stage, attempt, outcome, duration, model ("" if the attempt failed),
        tokens in/out, cost, input and output summaries.
    """
    return [
        attempt.stage,
        str(attempt.attempt_number),
        attempt.outcome,
        str(attempt.duration_ms),
        attempt.model or "",
        str(attempt.input_tokens),
        str(attempt.output_tokens),
        format_cost(attempt.cost_usd),
        _summarize_json(attempt.agent_input),
        _summarize_json(attempt.agent_output),
    ]


def _build_total_cells(attempts: list[AttemptRecord]) -> list[str]:
    """Sum the attempts' duration, tokens and cost into the TOTAL row's cells.

    Args:
        attempts: the case's trace records.

    Returns:
        Ten strings in COLUMN_WIDTH_BY_HEADER order; attempt, outcome, model, input
        and output are empty.
    """
    totals = sum_attempts(attempts)
    return [
        TOTAL_LABEL,
        "",
        "",
        str(totals.duration_ms),
        "",
        str(totals.input_tokens),
        str(totals.output_tokens),
        format_cost(totals.cost_usd),
        "",
        "",
    ]


def _summarize_json(values: dict[str, JsonValue]) -> str:
    """Show the start of an agent's input or output as compact JSON.

    Args:
        values: the agent_input or agent_output of a trace record.

    Returns:
        The JSON, cut to SUMMARY_MAX_CHARACTERS with "…" appended when it was longer.
    """
    full_json = json.dumps(values)
    if len(full_json) <= SUMMARY_MAX_CHARACTERS:
        return full_json
    return full_json[:SUMMARY_MAX_CHARACTERS] + TRUNCATION_MARK
