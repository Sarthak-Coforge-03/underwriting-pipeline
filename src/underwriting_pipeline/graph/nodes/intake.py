"""intake node: run intake_agent on the report with retries; escalate the case if it keeps failing."""

from langgraph.runtime import Runtime
from pydantic import JsonValue

from underwriting_pipeline.agents.intake import intake_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.escalation import build_escalation_update
from underwriting_pipeline.graph.nodes import INTAKE_NODE
from underwriting_pipeline.graph.retries import STEP_ERRORS, build_retrying
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import Applicant
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.telemetry.attempt_record import (
    build_attempt_record,
    build_failed_attempt_record,
)
from underwriting_pipeline.telemetry.otel import (
    STAGE_SPAN_NAME_PREFIX,
    set_attempt_attributes,
)


def intake_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Extract the applicant from the report, retrying transient failures; escalate if it can't.

    Args:
        state: the case so far; reads report_text.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock, tracer and sleep.

    Returns:
        {"applicant": the checked Applicant, "attempts": every attempt's record} on success,
        or build_escalation_update's escalated update once retries run out or on a
        non-retryable error. Never raises a step error.
    """
    context = runtime.context
    attempt_records: list[AttemptRecord] = []
    try:
        # tenacity counts the attempts and waits 1s, then 2s, between retryable failures.
        for attempt in build_retrying(context.sleep):
            with attempt:
                agent_result = _attempt_intake(
                    state.case_id,
                    state.report_text,
                    context,
                    attempt.retry_state.attempt_number,
                    attempt_records,
                )
    except STEP_ERRORS as error:
        return build_escalation_update(INTAKE_NODE, attempt_records, error)
    return {"applicant": agent_result.output, "attempts": attempt_records}


def _attempt_intake(
    case_id: str,
    report_text: str,
    context: PipelineContext,
    attempt_number: int,
    attempt_records: list[AttemptRecord],
) -> AgentResult[Applicant]:
    """Run intake_agent once, in its own span, and record the attempt either way.

    Args:
        case_id: the case, e.g. "MI-003".
        report_text: the submission's report.
        context: the run's dependencies.
        attempt_number: which try this is, from 1.
        attempt_records: the node's records so far; this attempt's record is appended.

    Returns:
        The agent's result.

    Raises:
        The agent's step error, after recording it, so tenacity can decide whether to retry.
    """
    agent_input: dict[str, JsonValue] = {"report_text": report_text}
    # One span per attempt, so each Claude call's SDK span nests under its own attempt.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + INTAKE_NODE,
        attributes={"case_id": case_id, "stage": INTAKE_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        try:
            agent_result = intake_agent(report_text, context.llm)
        except STEP_ERRORS as error:
            failed_record = build_failed_attempt_record(
                case_id=case_id,
                stage=INTAKE_NODE,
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
            stage=INTAKE_NODE,
            attempt_number=attempt_number,
            started_at=started_at,
            finished_at=context.get_current_time(),
            agent_input=agent_input,
            agent_result=agent_result,
        )
        attempt_records.append(attempt_record)
        set_attempt_attributes(stage_span, attempt_record)
    return agent_result
