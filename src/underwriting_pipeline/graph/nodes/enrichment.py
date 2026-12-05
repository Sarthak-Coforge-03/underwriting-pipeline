"""enrichment node: run enrichment_agent with retries; escalate the case if it keeps failing."""

from langgraph.runtime import Runtime
from pydantic import JsonValue

from underwriting_pipeline.agents.enrichment import enrichment_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.escalation import build_escalation_update
from underwriting_pipeline.graph.nodes import ENRICHMENT_NODE
from underwriting_pipeline.graph.retries import STEP_ERRORS, build_retrying
from underwriting_pipeline.graph.state_access import (
    require_applicant,
    require_borrower_records,
)
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import ApplicantDetails
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.records.models import BorrowerRecords
from underwriting_pipeline.telemetry.attempt_record import (
    build_attempt_record,
    build_failed_attempt_record,
)
from underwriting_pipeline.telemetry.otel import (
    STAGE_SPAN_NAME_PREFIX,
    set_attempt_attributes,
)


def enrichment_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Compare the applicant with the records, retrying transient failures; escalate if it can't.

    Args:
        state: the case so far; reads applicant.details and borrower_records.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock, tracer and sleep.

    Returns:
        {"enrichment": the checked Enrichment, "attempts": every attempt's record} on
        success, or build_escalation_update's escalated update once retries run out or
        on a non-retryable error. Never raises a step error.
    """
    context = runtime.context
    details = require_applicant(state).details
    borrower_records = require_borrower_records(state)
    attempt_records: list[AttemptRecord] = []
    try:
        # tenacity counts the attempts and waits 1s, then 2s, between retryable failures.
        for attempt in build_retrying(context.sleep):
            with attempt:
                agent_result = _attempt_enrichment(
                    state.case_id,
                    details,
                    borrower_records,
                    context,
                    attempt.retry_state.attempt_number,
                    attempt_records,
                )
    except STEP_ERRORS as error:
        return build_escalation_update(ENRICHMENT_NODE, attempt_records, error)
    return {"enrichment": agent_result.output, "attempts": attempt_records}


def _attempt_enrichment(
    case_id: str,
    details: ApplicantDetails,
    borrower_records: BorrowerRecords,
    context: PipelineContext,
    attempt_number: int,
    attempt_records: list[AttemptRecord],
) -> AgentResult[Enrichment]:
    """Run enrichment_agent once, in its own span, and record the attempt either way.

    Args:
        case_id: the case, e.g. "MI-003".
        details: intake's applicant details.
        borrower_records: fetch_records' credit report, employment record and valuation.
        context: the run's dependencies.
        attempt_number: which try this is, from 1.
        attempt_records: the node's records so far; this attempt's record is appended.

    Returns:
        The agent's result.

    Raises:
        The agent's step error, after recording it, so tenacity can decide whether to retry.
    """
    agent_input: dict[str, JsonValue] = {
        "details": details.model_dump(mode="json"),
        "borrower_records": borrower_records.model_dump(mode="json"),
    }
    # One span per attempt, so each Claude call's SDK span nests under its own attempt.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + ENRICHMENT_NODE,
        attributes={"case_id": case_id, "stage": ENRICHMENT_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        try:
            agent_result = enrichment_agent(details, borrower_records, context.llm)
        except STEP_ERRORS as error:
            failed_record = build_failed_attempt_record(
                case_id=case_id,
                stage=ENRICHMENT_NODE,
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
            stage=ENRICHMENT_NODE,
            attempt_number=attempt_number,
            started_at=started_at,
            finished_at=context.get_current_time(),
            agent_input=agent_input,
            agent_result=agent_result,
        )
        attempt_records.append(attempt_record)
        set_attempt_attributes(stage_span, attempt_record)
    return agent_result
