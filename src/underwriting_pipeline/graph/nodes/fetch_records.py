"""fetch_records node: look up the borrower's third-party records (deterministic; no LLM).

Kept as its own node so the lookup can later become a tool call without touching agents.
"""

from langgraph.runtime import Runtime

from underwriting_pipeline.data_access.errors import InvalidRecordId, RecordNotFound
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.errors import MissingBorrowerId
from underwriting_pipeline.graph.escalation import build_escalation_update
from underwriting_pipeline.graph.nodes import FETCH_RECORDS_NODE
from underwriting_pipeline.graph.state_access import require_applicant
from underwriting_pipeline.models.case_state import CaseState


def fetch_records_node(
    state: CaseState, runtime: Runtime[PipelineContext]
) -> dict[str, object]:
    """Look up the credit report, employment record and valuation for intake's borrower ID.

    Args:
        state: the case so far; reads applicant.details.borrower_id.
        runtime: LangGraph's runtime; runtime.context holds the records service.

    Returns:
        {"borrower_records": the borrower's BorrowerRecords}, or build_escalation_update's
        escalated update, with no attempts, if the borrower_id is missing or malformed
        (e.g. "B/1004"), or a record is missing. Not retried: reading the same data
        again gives the same answer.
    """
    borrower_id_evidence = require_applicant(state).details.borrower_id
    if borrower_id_evidence is None:
        return build_escalation_update(
            FETCH_RECORDS_NODE, [], MissingBorrowerId(FETCH_RECORDS_NODE)
        )
    records_service = runtime.context.borrower_records_service
    try:
        borrower_records = records_service.get_borrower_records(
            borrower_id_evidence.value
        )
    # A malformed ID is bad input from intake, not a bug, so it escalates the case
    # instead of stopping the whole batch.
    except (RecordNotFound, InvalidRecordId) as error:
        return build_escalation_update(FETCH_RECORDS_NODE, [], error)
    return {"borrower_records": borrower_records}
