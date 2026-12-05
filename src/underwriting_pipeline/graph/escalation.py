"""What happens when a step gives up: the case is marked escalated and routed to a code REFER."""

from typing import Literal

from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Decision
from underwriting_pipeline.telemetry.attempt_record import describe_failure

ESCALATED_STATUS = "escalated"
# route_on_status's answers; build.py maps each to the next node.
CONTINUE_ROUTE = "continue"
ESCALATE_ROUTE = "escalate"
Route = Literal["continue", "escalate"]


def build_escalation_update(
    stage: str, attempt_records: list[AttemptRecord], error: Exception
) -> dict[str, object]:
    """The state update a node returns once it gives up: escalated, with where and why.

    Args:
        stage: the step that failed, e.g. "risk_scoring".
        attempt_records: this step's own attempts in this run, all failed; empty for a
            code step. The attempts reducer appends them to the case's earlier records.
        error: the last attempt's error.

    Returns:
        {"attempts": attempt_records, "status": "escalated", "failed_stage": stage,
        "failure_reason": e.g. "risk_scoring failed after 3 attempts: timeout", or
        "fetch_records failed: record_not_found" when there were no attempts}.
    """
    return {
        "attempts": attempt_records,
        "status": ESCALATED_STATUS,
        "failed_stage": stage,
        "failure_reason": _describe_escalation(stage, len(attempt_records), error),
    }


def _describe_escalation(stage: str, attempt_count: int, error: Exception) -> str:
    """One line saying which step gave up, after how many tries, and why.

    Args:
        stage: the step that failed, e.g. "risk_scoring".
        attempt_count: how many attempts it made; 0 for a code step like fetch_records.
        error: the last error.

    Returns:
        e.g. "risk_scoring failed after 1 attempt: rejected", or
        "fetch_records failed: missing_input" when attempt_count is 0.
    """
    outcome = describe_failure(error)
    # A code step makes no attempts, and "after 0 attempts" would read as a bug.
    if attempt_count == 0:
        return f"{stage} failed: {outcome}"
    attempt_word = "attempt" if attempt_count == 1 else "attempts"
    return f"{stage} failed after {attempt_count} {attempt_word}: {outcome}"


def route_on_status(state: CaseState) -> Route:
    """After a step, go on to the next one, or to escalate if the step gave up.

    Args:
        state: the case after the step.

    Returns:
        "escalate" if the case is escalated, else "continue".
    """
    if state.status == ESCALATED_STATUS:
        return ESCALATE_ROUTE
    return CONTINUE_ROUTE


def build_escalation_decision(failure_reason: str, blockers: list[str]) -> Decision:
    """A REFER set by code for a human underwriter: why the pipeline stopped, then any blockers.

    Args:
        failure_reason: e.g. "risk_scoring failed after 3 attempts: timeout".
        blockers: what the lab rules say stops an approve, if known; else empty.

    Returns:
        Decision refer, with the failure reason first, no premium tier, decided_by
        "code_escalation".
    """
    reasons = [failure_reason]
    reasons.extend(blockers)
    return Decision(
        outcome="refer",
        reasons=reasons,
        premium_tier=None,
        decided_by="code_escalation",
    )
