"""Builds the trace record for one agent step from its result and two clock readings."""

from datetime import datetime

from pydantic import BaseModel, JsonValue

from underwriting_pipeline.llm.pricing import calculate_cost_usd
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.attempt import AttemptRecord

MILLISECONDS_PER_SECOND = 1000


def build_attempt_record(
    case_id: str,
    stage: str,
    started_at: datetime,
    finished_at: datetime,
    agent_input: dict[str, JsonValue],
    agent_result: AgentResult[BaseModel],
) -> AttemptRecord:
    """Turn a finished agent step into its trace record, priced at the model's rates.

    Args:
        case_id: the case, e.g. "MI-003".
        stage: the agent, e.g. "intake".
        started_at: the clock reading just before the agent ran (UTC).
        finished_at: the clock reading just after it returned (UTC).
        agent_input: what the agent was given, as JSON.
        agent_result: what the agent returned: output, model and token counts.

    Returns:
        An AttemptRecord with the duration, the output as JSON, and the cost.

    Raises:
        UnknownModelPrice: if agent_result.model has no price.
    """
    return AttemptRecord(
        case_id=case_id,
        stage=stage,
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
