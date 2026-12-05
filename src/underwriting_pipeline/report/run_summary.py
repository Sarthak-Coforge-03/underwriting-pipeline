"""A plain-text summary of a batch run: decision, cost and latency per case, then the batch total."""

from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.report.attempt_totals import sum_attempts
from underwriting_pipeline.report.text_table import (
    TOTAL_LABEL,
    format_cost,
    format_table,
)
from underwriting_pipeline.telemetry.attempt_record import measure_duration_ms

# Columns in display order, each header with its width in characters.
COLUMN_WIDTH_BY_HEADER = {
    "CASE": 8,
    "STATUS": 11,
    "OUTCOME": 8,
    "DECIDED_BY": 15,
    # Counts every attempt, retries included, not only each agent step once.
    "ATTEMPTS": 8,
    "LATENCY_MS": 10,
    "IN_TOKENS": 9,
    "OUT_TOKENS": 10,
    "COST_USD": 8,
}


def format_run_summary(final_states: list[CaseState]) -> str:
    """Lay out one row per case, then a TOTAL row for the whole batch.

    Latency is each case's wall-clock time, so it includes the record lookup and graph
    overhead, not only the agents. The TOTAL latency is what running the cases one after
    another takes.

    Args:
        final_states: the finished cases, as run_case returned them.

    Returns:
        The table as one string: a header, a rule, one row per case, a rule, the TOTAL row.
    """
    rows = []
    for final_state in final_states:
        rows.append(_build_case_cells(final_state))
    total_row = _build_total_cells(final_states)
    return format_table(COLUMN_WIDTH_BY_HEADER, rows, total_row)


def _build_case_cells(final_state: CaseState) -> list[str]:
    """Turn one finished case into its row's cells, in COLUMN_WIDTH_BY_HEADER order.

    Args:
        final_state: the finished case.

    Returns:
        Nine strings: case ID, status, outcome, decided by (both "" with no decision),
        attempts, latency, tokens in/out, cost.
    """
    totals = sum_attempts(final_state.attempts)
    outcome = ""
    decided_by = ""
    if final_state.decision is not None:
        outcome = final_state.decision.outcome
        decided_by = final_state.decision.decided_by
    return [
        final_state.case_id,
        final_state.status,
        outcome,
        decided_by,
        str(len(final_state.attempts)),
        str(_measure_case_latency_ms(final_state)),
        str(totals.input_tokens),
        str(totals.output_tokens),
        format_cost(totals.cost_usd),
    ]


def _build_total_cells(final_states: list[CaseState]) -> list[str]:
    """Sum attempts, latency, tokens and cost across the batch into the TOTAL row.

    Args:
        final_states: the finished cases.

    Returns:
        Nine strings in COLUMN_WIDTH_BY_HEADER order; status, outcome and decided by
        are empty.
    """
    all_attempts = []
    total_latency_ms = 0
    for final_state in final_states:
        all_attempts.extend(final_state.attempts)
        total_latency_ms += _measure_case_latency_ms(final_state)
    totals = sum_attempts(all_attempts)
    return [
        TOTAL_LABEL,
        "",
        "",
        "",
        str(len(all_attempts)),
        str(total_latency_ms),
        str(totals.input_tokens),
        str(totals.output_tokens),
        format_cost(totals.cost_usd),
    ]


def _measure_case_latency_ms(final_state: CaseState) -> int:
    """Wall-clock milliseconds from the case's start to its finish.

    Args:
        final_state: a finished case; finalize has set finished_at.

    Returns:
        The latency, e.g. 5000 for 5 seconds.

    Raises:
        ValueError: if the case has no finished_at, i.e. it didn't reach finalize.
    """
    if final_state.finished_at is None:
        raise ValueError(f"case {final_state.case_id} has no finished_at")
    return measure_duration_ms(final_state.started_at, final_state.finished_at)
