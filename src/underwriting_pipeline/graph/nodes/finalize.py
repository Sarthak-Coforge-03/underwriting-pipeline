"""finalize node: set the final status (deterministic; writing files is the CLI's job)."""

from langgraph.runtime import Runtime

from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.models.case_state import CaseState, CaseStatus

IN_PROGRESS_STATUS: CaseStatus = "in_progress"
COMPLETED_STATUS: CaseStatus = "completed"


def finalize_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Mark a case that ran through completed, keep an escalated one escalated, and set the finish time.

    Args:
        state: the case so far; reads status.
        runtime: LangGraph's runtime; runtime.context holds the clock.

    Returns:
        {"status": "completed", or the status as it was if not in progress,
        "finished_at": the current UTC time}.
    """
    final_status = state.status
    if state.status == IN_PROGRESS_STATUS:
        final_status = COMPLETED_STATUS
    return {"status": final_status, "finished_at": runtime.context.get_current_time()}
