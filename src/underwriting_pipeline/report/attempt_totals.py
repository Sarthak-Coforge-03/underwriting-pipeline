"""Sums a case's trace records, so every table totals them the same way."""

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.models.attempt import AttemptRecord


class AttemptTotals(BaseModel):
    """The summed numbers of a list of trace records.

    Attributes:
        duration_ms: total agent time, in milliseconds.
        input_tokens: total tokens sent.
        output_tokens: total tokens generated.
        cost_usd: total cost in US dollars.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    duration_ms: int
    input_tokens: int
    output_tokens: int
    cost_usd: float


def sum_attempts(attempts: list[AttemptRecord]) -> AttemptTotals:
    """Add up the duration, tokens and cost of the given trace records.

    Args:
        attempts: trace records, e.g. one case's CaseState.attempts.

    Returns:
        AttemptTotals; all zero for an empty list.
    """
    duration_ms = 0
    input_tokens = 0
    output_tokens = 0
    cost_usd = 0.0
    for attempt in attempts:
        duration_ms += attempt.duration_ms
        input_tokens += attempt.input_tokens
        output_tokens += attempt.output_tokens
        cost_usd += attempt.cost_usd
    return AttemptTotals(
        duration_ms=duration_ms,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
    )
