"""intake node: run intake_agent on the report and store the applicant."""

from langgraph.runtime import Runtime

from underwriting_pipeline.agents.intake import intake_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.nodes import INTAKE_NODE
from underwriting_pipeline.models.attempt import FIRST_ATTEMPT_NUMBER
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.telemetry.attempt_record import build_attempt_record
from underwriting_pipeline.telemetry.otel import (
    STAGE_SPAN_NAME_PREFIX,
    set_attempt_attributes,
)


def intake_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Extract the applicant from the report, and record the step for the trace and as a span.

    Args:
        state: the case so far; reads report_text.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock and tracer.

    Returns:
        {"applicant": the checked Applicant, "attempts": [this step's AttemptRecord]}.

    Raises:
        Whatever intake_agent raises; the run stops there for now.
    """
    context = runtime.context
    # The Anthropic SDK's span for the Claude call nests under this stage span.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + INTAKE_NODE,
        attributes={"case_id": state.case_id, "stage": INTAKE_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        agent_result = intake_agent(state.report_text, context.llm)
        finished_at = context.get_current_time()
        attempt_record = build_attempt_record(
            case_id=state.case_id,
            stage=INTAKE_NODE,
            attempt_number=FIRST_ATTEMPT_NUMBER,
            started_at=started_at,
            finished_at=finished_at,
            agent_input={"report_text": state.report_text},
            agent_result=agent_result,
        )
        set_attempt_attributes(stage_span, attempt_record)
    return {"applicant": agent_result.output, "attempts": [attempt_record]}
