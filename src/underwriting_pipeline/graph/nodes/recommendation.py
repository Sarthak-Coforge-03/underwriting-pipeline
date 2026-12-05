"""recommendation node: run recommendation_agent with retries; escalate the case if it keeps failing."""

from langgraph.runtime import Runtime
from pydantic import JsonValue

from underwriting_pipeline.agents.recommendation import recommendation_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.escalation import build_escalation_update
from underwriting_pipeline.graph.nodes import RECOMMENDATION_NODE
from underwriting_pipeline.graph.retries import STEP_ERRORS, build_retrying
from underwriting_pipeline.graph.state_access import (
    require_applicant,
    require_enrichment,
    require_risk,
)
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import Applicant
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Decision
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


def recommendation_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Propose the case's outcome, retrying transient failures; escalate if it can't.

    Args:
        state: the case so far; reads applicant, enrichment and risk.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock, tracer and sleep.

    Returns:
        {"decision": Claude's Decision, "attempts": every attempt's record} on success, or
        build_escalation_update's escalated update once retries run out or on a
        non-retryable error. Never raises a step error.
    """
    context = runtime.context
    applicant = require_applicant(state)
    enrichment = require_enrichment(state)
    risk = require_risk(state)
    attempt_records: list[AttemptRecord] = []
    try:
        # tenacity counts the attempts and waits 1s, then 2s, between retryable failures.
        for attempt in build_retrying(context.sleep):
            with attempt:
                agent_result = _attempt_recommendation(
                    state.case_id,
                    applicant,
                    enrichment,
                    risk,
                    context,
                    attempt.retry_state.attempt_number,
                    attempt_records,
                )
    except STEP_ERRORS as error:
        return build_escalation_update(RECOMMENDATION_NODE, attempt_records, error)
    return {"decision": agent_result.output, "attempts": attempt_records}


def _attempt_recommendation(
    case_id: str,
    applicant: Applicant,
    enrichment: Enrichment,
    risk: Risk,
    context: PipelineContext,
    attempt_number: int,
    attempt_records: list[AttemptRecord],
) -> AgentResult[Decision]:
    """Run recommendation_agent once, in its own span, and record the attempt either way.

    Args:
        case_id: the case, e.g. "MI-003".
        applicant: intake's result.
        enrichment: enrichment's result.
        risk: risk scoring's result.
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
        "risk": risk.model_dump(mode="json"),
    }
    # One span per attempt, so each Claude call's SDK span nests under its own attempt.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + RECOMMENDATION_NODE,
        attributes={"case_id": case_id, "stage": RECOMMENDATION_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        try:
            agent_result = recommendation_agent(
                applicant, enrichment, risk, context.llm
            )
        except STEP_ERRORS as error:
            failed_record = build_failed_attempt_record(
                case_id=case_id,
                stage=RECOMMENDATION_NODE,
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
            stage=RECOMMENDATION_NODE,
            attempt_number=attempt_number,
            started_at=started_at,
            finished_at=context.get_current_time(),
            agent_input=agent_input,
            agent_result=agent_result,
        )
        attempt_records.append(attempt_record)
        set_attempt_attributes(stage_span, attempt_record)
    return agent_result
