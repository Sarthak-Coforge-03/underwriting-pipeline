"""enrichment node: run enrichment_agent on the applicant and the fetched records."""

from langgraph.runtime import Runtime

from underwriting_pipeline.agents.enrichment import enrichment_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.nodes import ENRICHMENT_NODE
from underwriting_pipeline.graph.state_access import (
    require_applicant,
    require_borrower_records,
)
from underwriting_pipeline.models.attempt import FIRST_ATTEMPT_NUMBER
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.telemetry.attempt_record import build_attempt_record
from underwriting_pipeline.telemetry.otel import (
    STAGE_SPAN_NAME_PREFIX,
    set_attempt_attributes,
)


def enrichment_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Compare the applicant with the records, and record the step for the trace and as a span.

    Args:
        state: the case so far; reads applicant.details and borrower_records.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock and tracer.

    Returns:
        {"enrichment": the checked Enrichment, "attempts": [this step's AttemptRecord]}.

    Raises:
        Whatever enrichment_agent raises; the run stops there for now.
    """
    context = runtime.context
    details = require_applicant(state).details
    borrower_records = require_borrower_records(state)
    # The Anthropic SDK's span for the Claude call nests under this stage span.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + ENRICHMENT_NODE,
        attributes={"case_id": state.case_id, "stage": ENRICHMENT_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        agent_result = enrichment_agent(details, borrower_records, context.llm)
        finished_at = context.get_current_time()
        attempt_record = build_attempt_record(
            case_id=state.case_id,
            stage=ENRICHMENT_NODE,
            attempt_number=FIRST_ATTEMPT_NUMBER,
            started_at=started_at,
            finished_at=finished_at,
            agent_input={
                "details": details.model_dump(mode="json"),
                "borrower_records": borrower_records.model_dump(mode="json"),
            },
            agent_result=agent_result,
        )
        set_attempt_attributes(stage_span, attempt_record)
    return {"enrichment": agent_result.output, "attempts": [attempt_record]}
