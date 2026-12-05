"""A few plain-text lines under a case's trace table: the decision, who set it, and why."""

from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Decision

NO_DECISION_TEXT = "No decision"
REASON_BULLET = "  - "


def format_decision(final_state: CaseState) -> str:
    """Describe the case's decision, the step that failed if it escalated, and each reason.

    Args:
        final_state: the finished case.

    Returns:
        e.g. "Decision: REFER (set by code_escalation)\\nFailed stage: risk_scoring\\n
        Reasons:\\n  - risk_scoring failed after 3 attempts: timeout"; "No decision"
        if the case has none.
    """
    decision = final_state.decision
    if decision is None:
        return NO_DECISION_TEXT
    lines = [_describe_outcome(decision)]
    if final_state.failed_stage is not None:
        lines.append(f"Failed stage: {final_state.failed_stage}")
    lines.append("Reasons:")
    for reason in decision.reasons:
        lines.append(REASON_BULLET + reason)
    return "\n".join(lines)


def _describe_outcome(decision: Decision) -> str:
    """One line with the outcome, the premium tier if priced, and who decided.

    Args:
        decision: the case's decision.

    Returns:
        e.g. "Decision: APPROVE, premium standard (set by llm)" or
        "Decision: REFER (set by code_override)".
    """
    outcome_text = decision.outcome.upper()
    if decision.premium_tier is not None:
        outcome_text = f"{outcome_text}, premium {decision.premium_tier}"
    return f"Decision: {outcome_text} (set by {decision.decided_by})"
