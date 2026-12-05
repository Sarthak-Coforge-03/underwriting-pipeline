"""Builds the pipeline graph and runs one case through it."""

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.escalation import (
    CONTINUE_ROUTE,
    ESCALATE_ROUTE,
    route_on_status,
)
from underwriting_pipeline.graph.nodes import (
    DECISION_CHECK_NODE,
    ENRICHMENT_NODE,
    ESCALATE_NODE,
    FETCH_RECORDS_NODE,
    FINALIZE_NODE,
    INTAKE_NODE,
    RECOMMENDATION_NODE,
    RISK_SCORING_NODE,
)
from underwriting_pipeline.graph.nodes.decision_check import decision_check_node
from underwriting_pipeline.graph.nodes.enrichment import enrichment_node
from underwriting_pipeline.graph.nodes.escalate import escalate_node
from underwriting_pipeline.graph.nodes.fetch_records import fetch_records_node
from underwriting_pipeline.graph.nodes.finalize import finalize_node
from underwriting_pipeline.graph.nodes.intake import intake_node
from underwriting_pipeline.graph.nodes.recommendation import recommendation_node
from underwriting_pipeline.graph.nodes.risk_scoring import risk_scoring_node
from underwriting_pipeline.models.case_state import CaseState, start_case
from underwriting_pipeline.submissions.models import Submission
from underwriting_pipeline.telemetry.langsmith import build_run_config
from underwriting_pipeline.telemetry.otel import CASE_SPAN_NAME

# Each step that can give up, and where the case goes next if it doesn't.
NEXT_NODE_BY_STEP_NODE = {
    INTAKE_NODE: FETCH_RECORDS_NODE,
    FETCH_RECORDS_NODE: ENRICHMENT_NODE,
    ENRICHMENT_NODE: RISK_SCORING_NODE,
    RISK_SCORING_NODE: RECOMMENDATION_NODE,
    RECOMMENDATION_NODE: DECISION_CHECK_NODE,
}


def build_graph() -> CompiledStateGraph:
    """Wire intake → fetch_records → enrichment → risk_scoring → recommendation →
    decision_check → finalize; any step that gives up goes to escalate → finalize.

    Returns:
        The compiled graph; invoke it with a CaseState and a PipelineContext.
    """
    graph = StateGraph(CaseState, context_schema=PipelineContext)
    graph.add_node(INTAKE_NODE, intake_node)
    graph.add_node(FETCH_RECORDS_NODE, fetch_records_node)
    graph.add_node(ENRICHMENT_NODE, enrichment_node)
    graph.add_node(RISK_SCORING_NODE, risk_scoring_node)
    graph.add_node(RECOMMENDATION_NODE, recommendation_node)
    graph.add_node(DECISION_CHECK_NODE, decision_check_node)
    graph.add_node(ESCALATE_NODE, escalate_node)
    graph.add_node(FINALIZE_NODE, finalize_node)
    graph.add_edge(START, INTAKE_NODE)
    for step_node, next_node in NEXT_NODE_BY_STEP_NODE.items():
        graph.add_conditional_edges(
            step_node,
            route_on_status,
            {CONTINUE_ROUTE: next_node, ESCALATE_ROUTE: ESCALATE_NODE},
        )
    graph.add_edge(ESCALATE_NODE, FINALIZE_NODE)
    graph.add_edge(DECISION_CHECK_NODE, FINALIZE_NODE)
    graph.add_edge(FINALIZE_NODE, END)
    return graph.compile()


def run_case(submission: Submission, context: PipelineContext) -> CaseState:
    """Run one submission through the whole graph.

    Args:
        submission: the checked submission, e.g. from SubmissionService.
        context: the run's dependencies (LLM, records service, clock, tracer).

    Returns:
        The final CaseState, with each step's result and one trace record per agent.
        The run's spans are written through context.tracer, under one case span.

    Raises:
        Whatever a node raises; the run stops there for now.
    """
    initial_state = start_case(submission, started_at=context.get_current_time())
    graph = build_graph()
    # Every stage span, and the SDK's Claude call spans, nest under this one.
    with context.tracer.start_as_current_span(
        CASE_SPAN_NAME, attributes={"case_id": submission.case_id}
    ):
        # invoke returns the final state as a plain dict, so it's validated back into CaseState.
        final_values = graph.invoke(
            initial_state,
            context=context,
            config=build_run_config(submission.case_id),
        )
    return CaseState.model_validate(final_values)
