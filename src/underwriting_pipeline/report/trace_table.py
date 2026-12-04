"""A plain-text table of a case's trace records, narrow enough for a terminal screenshot."""

import json

from pydantic import JsonValue

from underwriting_pipeline.models.attempt import AttemptRecord

# Columns in display order, each header with its width in characters.
COLUMN_WIDTH_BY_HEADER = {
    "STAGE": 12,
    "DURATION_MS": 11,
    "MODEL": 22,
    "IN_TOKENS": 9,
    "OUT_TOKENS": 10,
    "COST_USD": 8,
    "INPUT": 42,
    "OUTPUT": 42,
}
COLUMN_SEPARATOR = "  "
SUMMARY_MAX_CHARACTERS = 40
TRUNCATION_MARK = "…"
COST_DISPLAY_DECIMAL_PLACES = 4
TOTAL_LABEL = "TOTAL"


def format_trace_table(attempts: list[AttemptRecord]) -> str:
    """Lay out one row per agent step, then a row totalling duration, tokens and cost.

    The full input and output are in traces/<case_id>.jsonl; the table shows the start of each.

    Args:
        attempts: the case's trace records, in the order they ran.

    Returns:
        The table as one string: a header, a rule, one row per attempt, a rule, the TOTAL row.
    """
    header_cells = list(COLUMN_WIDTH_BY_HEADER.keys())
    rule = "-" * len(_format_row(header_cells))

    lines = [_format_row(header_cells), rule]
    for attempt in attempts:
        lines.append(_format_row(_build_attempt_cells(attempt)))
    lines.append(rule)
    lines.append(_format_row(_build_total_cells(attempts)))
    return "\n".join(lines)


def _build_attempt_cells(attempt: AttemptRecord) -> list[str]:
    """Turn one trace record into its row's cells, in COLUMNS order.

    Args:
        attempt: one agent step's trace record.

    Returns:
        Eight strings in COLUMN_WIDTH_BY_HEADER order: stage, duration, model,
        tokens in/out, cost, input and output summaries.
    """
    return [
        attempt.stage,
        str(attempt.duration_ms),
        attempt.model,
        str(attempt.input_tokens),
        str(attempt.output_tokens),
        _format_cost(attempt.cost_usd),
        _summarize_json(attempt.agent_input),
        _summarize_json(attempt.agent_output),
    ]


def _build_total_cells(attempts: list[AttemptRecord]) -> list[str]:
    """Sum the attempts' duration, tokens and cost into the TOTAL row's cells.

    Args:
        attempts: the case's trace records.

    Returns:
        Eight strings in COLUMN_WIDTH_BY_HEADER order; model, input and output are empty.
    """
    total_duration_ms = 0
    total_input_tokens = 0
    total_output_tokens = 0
    total_cost_usd = 0.0
    for attempt in attempts:
        total_duration_ms += attempt.duration_ms
        total_input_tokens += attempt.input_tokens
        total_output_tokens += attempt.output_tokens
        total_cost_usd += attempt.cost_usd
    return [
        TOTAL_LABEL,
        str(total_duration_ms),
        "",
        str(total_input_tokens),
        str(total_output_tokens),
        _format_cost(total_cost_usd),
        "",
        "",
    ]


def _format_row(cells: list[str]) -> str:
    """Pad each cell to its column's width and join them into one line.

    Args:
        cells: one string per column, in COLUMN_WIDTH_BY_HEADER order.

    Returns:
        The line, without trailing spaces.
    """
    column_widths = list(COLUMN_WIDTH_BY_HEADER.values())
    padded_cells = []
    for cell, column_width in zip(cells, column_widths, strict=True):
        padded_cells.append(cell.ljust(column_width))
    return COLUMN_SEPARATOR.join(padded_cells).rstrip()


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


def _format_cost(cost_usd: float) -> str:
    """Show a cost in dollars to COST_DISPLAY_DECIMAL_PLACES, e.g. 0.0456.

    Args:
        cost_usd: the cost in US dollars.

    Returns:
        The cost as a fixed-point string, without a currency sign.
    """
    return f"{cost_usd:.{COST_DISPLAY_DECIMAL_PLACES}f}"
