"""escalate node: a step gave up, so code refers the case to a human underwriter."""

from langgraph.runtime import Runtime

from underwriting_pipeline.checks.decision_check import find_approve_blockers
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.escalation import build_escalation_decision
from underwriting_pipeline.graph.nodes import ESCALATE_NODE
from underwriting_pipeline.graph.state_access import require_failure_reason
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.telemetry.otel import STAGE_SPAN_NAME_PREFIX


def escalate_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Set a REFER by code with the failure reason, plus the approve blockers when they're known.

    Args:
        state: the escalated case; reads failure_reason, and applicant, enrichment and
            risk if the steps before the failure stored them.
        runtime: LangGraph's runtime; runtime.context holds the tracer.

    Returns:
        {"decision": the code REFER, "approve_blockers": the blockers, empty if the
        failure came before risk scoring finished}.
    """
    failure_reason = require_failure_reason(state)
    with runtime.context.tracer.start_as_current_span(
        STAGE_SPAN_NAME_PREFIX + ESCALATE_NODE,
        attributes={
            "case_id": state.case_id,
            "stage": ESCALATE_NODE,
            "failed_stage": state.failed_stage or "",
        },
    ):
        blockers = _find_known_blockers(state)
        decision = build_escalation_decision(failure_reason, blockers)
    return {"decision": decision, "approve_blockers": blockers}


def _find_known_blockers(state: CaseState) -> list[str]:
    """The approve blockers, if every step they're read from finished before the failure.

    Args:
        state: the escalated case.

    Returns:
        find_approve_blockers' reasons, or [] if applicant, enrichment or risk is missing.
    """
    if state.applicant is None or state.enrichment is None or state.risk is None:
        return []
    return find_approve_blockers(state.applicant, state.enrichment, state.risk)
