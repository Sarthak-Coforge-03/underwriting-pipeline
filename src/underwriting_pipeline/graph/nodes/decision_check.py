"""decision_check node: code's guard on the recommendation; a blocked approve becomes refer."""

from langgraph.runtime import Runtime

from underwriting_pipeline.checks.decision_check import (
    find_approve_blockers,
    override_blocked_approve,
)
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.nodes import DECISION_CHECK_NODE
from underwriting_pipeline.graph.state_access import (
    require_applicant,
    require_decision,
    require_enrichment,
    require_risk,
)
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.telemetry.otel import STAGE_SPAN_NAME_PREFIX


def decision_check_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Find what blocks an approve, keep it on the case, and override a blocked approve.

    A span, but no AttemptRecord: there's no LLM call, so the attempts trace stays one per agent.

    Args:
        state: the case so far; reads applicant, enrichment, risk and decision.
        runtime: LangGraph's runtime; runtime.context holds the tracer.

    Returns:
        {"decision": the checked Decision, "approve_blockers": the blockers found}.
    """
    applicant = require_applicant(state)
    enrichment = require_enrichment(state)
    risk = require_risk(state)
    decision = require_decision(state)
    with runtime.context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + DECISION_CHECK_NODE,
        attributes={"case_id": state.case_id, "stage": DECISION_CHECK_NODE},
    ) as stage_span:
        blockers = find_approve_blockers(applicant, enrichment, risk)
        checked_decision = override_blocked_approve(decision, blockers)
        # Lets overrides be filtered in the OTel file without reading the case files.
        stage_span.set_attribute("overridden", checked_decision != decision)
        stage_span.set_attribute("blocker_count", len(blockers))
    return {"decision": checked_decision, "approve_blockers": blockers}
