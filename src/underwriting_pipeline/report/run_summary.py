"""A plain-text summary of a batch run: decision, cost and latency per case, the batch
total and average, and what 1,000 cases would cost and take."""

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.report.attempt_totals import AttemptTotals, sum_attempts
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
AVERAGE_LABEL = "AVERAGE"
# The batch size the cost and time projection is quoted for.
PROJECTION_CASE_COUNT = 1000
MILLISECONDS_PER_HOUR = 3_600_000


class BatchTotals(BaseModel):
    """The whole batch's sums, from which the TOTAL row, AVERAGE row and projection come.

    Attributes:
        case_count: how many cases ran.
        attempt_count: every attempt across the batch, retries included.
        latency_ms: the cases' wall-clock times added up, as if run one after another.
        attempt_totals: the summed tokens and cost of every attempt.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_count: int
    attempt_count: int
    latency_ms: int
    attempt_totals: AttemptTotals


def format_run_summary(final_states: list[CaseState]) -> str:
    """Lay out one row per case, TOTAL and AVERAGE rows, then the per-1,000-cases line.

    Latency is each case's wall-clock time, so it includes the record lookup and graph
    overhead, not only the agents. The TOTAL latency is what running the cases one after
    another takes.

    Args:
        final_states: the finished cases, as run_case returned them.

    Returns:
        The table as one string: a header, a rule, one row per case, a rule, TOTAL,
        AVERAGE, then e.g. "Per 1,000 cases: $64.80, 0.97 h run one after another".
        With no cases, only the TOTAL row follows the rule, since there's nothing to average.
    """
    rows = []
    for final_state in final_states:
        rows.append(_build_case_cells(final_state))
    batch_totals = _sum_batch(final_states)
    total_row = _build_total_cells(batch_totals)
    if batch_totals.case_count == 0:
        return format_table(COLUMN_WIDTH_BY_HEADER, rows, [total_row])
    average_row = _build_average_cells(batch_totals)
    table = format_table(COLUMN_WIDTH_BY_HEADER, rows, [total_row, average_row])
    return table + "\n" + _describe_projection(batch_totals)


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


def _sum_batch(final_states: list[CaseState]) -> BatchTotals:
    """Add up attempts, latency, tokens and cost across every case.

    Args:
        final_states: the finished cases.

    Returns:
        BatchTotals; all zero for an empty batch.
    """
    all_attempts = []
    latency_ms = 0
    for final_state in final_states:
        all_attempts.extend(final_state.attempts)
        latency_ms += _measure_case_latency_ms(final_state)
    return BatchTotals(
        case_count=len(final_states),
        attempt_count=len(all_attempts),
        latency_ms=latency_ms,
        attempt_totals=sum_attempts(all_attempts),
    )


def _build_total_cells(batch_totals: BatchTotals) -> list[str]:
    """The TOTAL row: the batch's attempts, latency, tokens and cost.

    Args:
        batch_totals: the batch's sums.

    Returns:
        Nine strings in COLUMN_WIDTH_BY_HEADER order; status, outcome and decided by
        are empty.
    """
    return [
        TOTAL_LABEL,
        "",
        "",
        "",
        str(batch_totals.attempt_count),
        str(batch_totals.latency_ms),
        str(batch_totals.attempt_totals.input_tokens),
        str(batch_totals.attempt_totals.output_tokens),
        format_cost(batch_totals.attempt_totals.cost_usd),
    ]


def _build_average_cells(batch_totals: BatchTotals) -> list[str]:
    """The AVERAGE row: each TOTAL divided by the number of cases.

    Args:
        batch_totals: the batch's sums; case_count must be above 0.

    Returns:
        Nine strings in COLUMN_WIDTH_BY_HEADER order: attempts to 1 decimal place,
        latency and tokens rounded to whole numbers, cost to 4 decimal places;
        status, outcome and decided by are empty.
    """
    case_count = batch_totals.case_count
    attempt_totals = batch_totals.attempt_totals
    return [
        AVERAGE_LABEL,
        "",
        "",
        "",
        f"{batch_totals.attempt_count / case_count:.1f}",
        str(round(batch_totals.latency_ms / case_count)),
        str(round(attempt_totals.input_tokens / case_count)),
        str(round(attempt_totals.output_tokens / case_count)),
        format_cost(attempt_totals.cost_usd / case_count),
    ]


def _describe_projection(batch_totals: BatchTotals) -> str:
    """What PROJECTION_CASE_COUNT average cases would cost, and take run one after another.

    Args:
        batch_totals: the batch's sums; case_count must be above 0.

    Returns:
        e.g. "Per 1,000 cases: $64.80, 0.97 h run one after another".
    """
    case_count = batch_totals.case_count
    average_cost_usd = batch_totals.attempt_totals.cost_usd / case_count
    average_latency_ms = batch_totals.latency_ms / case_count
    projected_cost_usd = average_cost_usd * PROJECTION_CASE_COUNT
    projected_hours = average_latency_ms * PROJECTION_CASE_COUNT / MILLISECONDS_PER_HOUR
    return (
        f"Per {PROJECTION_CASE_COUNT:,} cases: ${projected_cost_usd:,.2f}, "
        f"{projected_hours:.2f} h run one after another"
    )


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
