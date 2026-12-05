"""recommendation node: run recommendation_agent on the applicant, enrichment and risk."""

from langgraph.runtime import Runtime

from underwriting_pipeline.agents.recommendation import recommendation_agent
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.nodes import RECOMMENDATION_NODE
from underwriting_pipeline.graph.state_access import (
    require_applicant,
    require_enrichment,
    require_risk,
)
from underwriting_pipeline.models.attempt import FIRST_ATTEMPT_NUMBER
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.telemetry.attempt_record import build_attempt_record
from underwriting_pipeline.telemetry.otel import (
    STAGE_SPAN_NAME_PREFIX,
    set_attempt_attributes,
)


def recommendation_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Propose the case's outcome, and record the step for the trace and as a span.

    Args:
        state: the case so far; reads applicant, enrichment and risk.
        runtime: LangGraph's runtime; runtime.context holds the LLM, clock and tracer.

    Returns:
        {"decision": Claude's Decision, "attempts": [this step's AttemptRecord]}.

    Raises:
        Whatever recommendation_agent raises; the run stops there for now.
    """
    context = runtime.context
    applicant = require_applicant(state)
    enrichment = require_enrichment(state)
    risk = require_risk(state)
    # The Anthropic SDK's span for the Claude call nests under this stage span.
    with context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + RECOMMENDATION_NODE,
        attributes={"case_id": state.case_id, "stage": RECOMMENDATION_NODE},
    ) as stage_span:
        started_at = context.get_current_time()
        agent_result = recommendation_agent(applicant, enrichment, risk, context.llm)
        finished_at = context.get_current_time()
        attempt_record = build_attempt_record(
            case_id=state.case_id,
            stage=RECOMMENDATION_NODE,
            attempt_number=FIRST_ATTEMPT_NUMBER,
            started_at=started_at,
            finished_at=finished_at,
            agent_input={
                "applicant": applicant.model_dump(mode="json"),
                "enrichment": enrichment.model_dump(mode="json"),
                "risk": risk.model_dump(mode="json"),
            },
            agent_result=agent_result,
        )
        set_attempt_attributes(stage_span, attempt_record)
    return {"decision": agent_result.output, "attempts": [attempt_record]}
