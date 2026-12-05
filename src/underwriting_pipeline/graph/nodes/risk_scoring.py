"""risk_scoring node: run risk_scoring_agent with retries; escalate the case if it keeps failing."""

from langgraph.runtime import Runtime
from pydantic import JsonValue

from underwriting_pipeline.agents.risk_scoring import risk_scoring_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.escalation import build_escalation_update
from underwriting_pipeline.graph.nodes import RISK_SCORING_NODE
from underwriting_pipeline.graph.retries import STEP_ERRORS, build_retrying
from underwriting_pipeline.graph.state_access import (
    require_applicant,
    require_enrichment,
)
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import Applicant
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.models.risk import Risk
from underwriting_pipeline.telemetry.attempt_record import (
    build_attempt_record,
    build_failed_attempt_record,
)
from underwriting_pipeline.telemetry.otel import (
    STAGE_SPAN_NAME_PREFIX,
    set_attempt_attributes,
)


def risk_scoring_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Score the case's risk, retrying transient failures; escalate if it can't.

    Args:
        state: the case so far; reads applicant and enrichment.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock, tracer and sleep.

    Returns:
        {"risk": the scored Risk, "attempts": every attempt's record} on success, or
        build_escalation_update's escalated update once retries run out or on a
        non-retryable error. Never raises a step error.
    """
    context = runtime.context
    applicant = require_applicant(state)
    enrichment = require_enrichment(state)
    attempt_records: list[AttemptRecord] = []
    try:
        # tenacity counts the attempts and waits 1s, then 2s, between retryable failures.
        for attempt in build_retrying(context.sleep):
            with attempt:
                agent_result = _attempt_risk_scoring(
                    state.case_id,
                    applicant,
                    enrichment,
                    context,
                    attempt.retry_state.attempt_number,
                    attempt_records,
                )
    except STEP_ERRORS as error:
        return build_escalation_update(RISK_SCORING_NODE, attempt_records, error)
    return {"risk": agent_result.output, "attempts": attempt_records}


def _attempt_risk_scoring(
    case_id: str,
    applicant: Applicant,
    enrichment: Enrichment,
    context: PipelineContext,
    attempt_number: int,
    attempt_records: list[AttemptRecord],
) -> AgentResult[Risk]:
    """Run risk_scoring_agent once, in its own span, and record the attempt either way.

    Args:
        case_id: the case, e.g. "MI-003".
        applicant: intake's result.
        enrichment: enrichment's result.
        context: the run's dependencies.
        attempt_number: which try this is, from 1.
        attempt_records: the node's records so far; this attempt's record is appended.

    Returns:
        The agent's result.

    Raises:
        The agent's step error, after recording it, so tenacity can decide whether to retry.
    """
    agent_input: dict[str, JsonValue] = {
        "applicant": applicant.model_dump(mode="json"),
        "enrichment": enrichment.model_dump(mode="json"),
    }
    # One span per attempt, so each Claude call's SDK span nests under its own attempt.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + RISK_SCORING_NODE,
        attributes={"case_id": case_id, "stage": RISK_SCORING_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        try:
            agent_result = risk_scoring_agent(applicant, enrichment, context.llm)
        except STEP_ERRORS as error:
            failed_record = build_failed_attempt_record(
                case_id=case_id,
                stage=RISK_SCORING_NODE,
                attempt_number=attempt_number,
                started_at=started_at,
                finished_at=context.get_current_time(),
                agent_input=agent_input,
                error=error,
            )
            attempt_records.append(failed_record)
            set_attempt_attributes(stage_span, failed_record)
            raise
        attempt_record = build_attempt_record(
            case_id=case_id,
            stage=RISK_SCORING_NODE,
            attempt_number=attempt_number,
            started_at=started_at,
            finished_at=context.get_current_time(),
            agent_input=agent_input,
            agent_result=agent_result,
        )
        attempt_records.append(attempt_record)
        set_attempt_attributes(stage_span, attempt_record)
    return agent_result
