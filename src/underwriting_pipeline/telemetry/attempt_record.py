"""Builds the trace record for one agent attempt, successful or failed, from two clock readings."""

from datetime import datetime

from pydantic import BaseModel, JsonValue

from underwriting_pipeline.data_access.errors import InvalidRecordId, RecordNotFound
from underwriting_pipeline.graph.errors import MissingBorrowerId
from underwriting_pipeline.llm.errors import (
    InvalidAgentOutput,
    LlmRequestRejected,
    LlmTimeout,
    LlmUnavailable,
)
from underwriting_pipeline.llm.pricing import calculate_cost_usd
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.attempt import AttemptOutcome, AttemptRecord
from underwriting_pipeline.rules.errors import MissingRiskInput

MILLISECONDS_PER_SECOND = 1000
OK_OUTCOME: AttemptOutcome = "ok"
# Each error a pipeline step may raise, with the outcome the trace shows for it.
OUTCOME_BY_ERROR_TYPE: dict[type[Exception], AttemptOutcome] = {
    LlmTimeout: "timeout",
    LlmUnavailable: "unavailable",
    LlmRequestRejected: "rejected",
    InvalidAgentOutput: "invalid_output",
    RecordNotFound: "record_not_found",
    MissingRiskInput: "missing_input",
    MissingBorrowerId: "missing_input",
    InvalidRecordId: "invalid_input",
}


def build_attempt_record(
    case_id: str,
    stage: str,
    attempt_number: int,
    started_at: datetime,
    finished_at: datetime,
    agent_input: dict[str, JsonValue],
    agent_result: AgentResult[BaseModel],
) -> AttemptRecord:
    """Turn a successful agent attempt into its trace record, priced at the model's rates.

    Args:
        case_id: the case, e.g. "MI-003".
        stage: the agent, e.g. "intake".
        attempt_number: which try this was at the stage, from 1.
        started_at: the clock reading just before the agent ran (UTC).
        finished_at: the clock reading just after it returned (UTC).
        agent_input: what the agent was given, as JSON.
        agent_result: what the agent returned: output, model and token counts.

    Returns:
        An AttemptRecord with outcome "ok", the duration, the output as JSON, and the cost.

    Raises:
        UnknownModelPrice: if agent_result.model has no price.
    """
    return AttemptRecord(
        case_id=case_id,
        stage=stage,
        attempt_number=attempt_number,
        outcome=OK_OUTCOME,
        error=None,
        started_at=started_at,
        duration_ms=measure_duration_ms(started_at, finished_at),
        agent_input=agent_input,
        agent_output=agent_result.output.model_dump(mode="json"),
        model=agent_result.model,
        input_tokens=agent_result.input_tokens,
        output_tokens=agent_result.output_tokens,
        cost_usd=calculate_cost_usd(
            agent_result.model, agent_result.input_tokens, agent_result.output_tokens
        ),
    )


def build_failed_attempt_record(
    case_id: str,
    stage: str,
    attempt_number: int,
    started_at: datetime,
    finished_at: datetime,
    agent_input: dict[str, JsonValue],
    error: Exception,
) -> AttemptRecord:
    """Turn a failed agent attempt into its trace record, so every try shows in the trace.

    Args:
        case_id: the case, e.g. "MI-003".
        stage: the agent, e.g. "risk_scoring".
        attempt_number: which try this was at the stage, from 1.
        started_at: the clock reading just before the agent ran (UTC).
        finished_at: the clock reading when it failed (UTC).
        agent_input: what the agent was given, as JSON.
        error: what it raised, e.g. LlmTimeout.

    Returns:
        An AttemptRecord with the failure's outcome and message, no output or model,
        0 tokens and $0: a failed call's tokens aren't reported back.

    Raises:
        TypeError: if error isn't one a pipeline step is expected to raise.
    """
    return AttemptRecord(
        case_id=case_id,
        stage=stage,
        attempt_number=attempt_number,
        outcome=describe_failure(error),
        error=str(error),
        started_at=started_at,
        duration_ms=measure_duration_ms(started_at, finished_at),
        agent_input=agent_input,
        agent_output={},
        model=None,
        input_tokens=0,
        output_tokens=0,
        cost_usd=0.0,
    )


def describe_failure(error: Exception) -> AttemptOutcome:
    """Name the kind of failure for the trace, e.g. "timeout" for LlmTimeout.

    Args:
        error: what a pipeline step raised.

    Returns:
        The outcome from OUTCOME_BY_ERROR_TYPE.

    Raises:
        TypeError: if error isn't one a pipeline step is expected to raise, so an
            unexpected bug is never labelled as an ordinary failure.
    """
    for error_type, outcome in OUTCOME_BY_ERROR_TYPE.items():
        if isinstance(error, error_type):
            return outcome
    raise TypeError(f"no trace outcome for {type(error).__name__}: {error}")


def measure_duration_ms(started_at: datetime, finished_at: datetime) -> int:
    """Whole milliseconds between two clock readings; used for steps and whole cases.

    Args:
        started_at: the reading before the step or case.
        finished_at: the reading after it.

    Returns:
        The duration, e.g. 1500 for 1.5 seconds.
    """
    elapsed_seconds = (finished_at - started_at).total_seconds()
    return round(elapsed_seconds * MILLISECONDS_PER_SECOND)
