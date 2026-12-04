"""finalize node: mark the case completed (deterministic; writing files is the CLI's job)."""

from langgraph.runtime import Runtime

from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.models.case_state import CaseState


def finalize_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Set the final status and the finish time.

    Args:
        state: the case so far; not read.
        runtime: LangGraph's runtime; runtime.context holds the clock.

    Returns:
        {"status": "completed", "finished_at": the current UTC time}.
    """
    return {"status": "completed", "finished_at": runtime.context.get_current_time()}
