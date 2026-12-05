from datetime import UTC, datetime

from langgraph.runtime import Runtime
from opentelemetry.trace import NoOpTracer

from tests.fakes import FakeLlmAdapter, RecordingSleep
from tests.samples import (
    REPORT_TEXT_MI003,
    build_b1003_records_service,
    build_mi003_details,
    build_mi003_extraction,
)
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.graph.nodes.fetch_records import fetch_records_node
from underwriting_pipeline.models.applicant import Applicant, IntakeFlag, IntakeFlags
from underwriting_pipeline.models.case_state import CaseState

STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)


def test_fetch_records_node_missing_borrower_id_escalates() -> None:
    """An applicant whose borrower_id is null can't have records looked up, so the case escalates."""
    details = build_mi003_details().model_copy(update={"borrower_id": None})
    missing_borrower_id_flag = IntakeFlag(item_id="F1", description="borrower_id")
    flags = IntakeFlags(
        missing_required_fields=[missing_borrower_id_flag],
        conflicts=[],
        pending_documents=[],
    )
    state = CaseState(
        case_id="MI-003",
        status="in_progress",
        report_text=REPORT_TEXT_MI003,
        started_at=STARTED_AT,
        applicant=Applicant(details=details, flags=flags),
    )
    context = PipelineContext(
        llm=FakeLlmAdapter(build_mi003_extraction(details)),
        borrower_records_service=build_b1003_records_service(),
        get_current_time=lambda: STARTED_AT,
        tracer=NoOpTracer(),
        sleep=RecordingSleep(),
    )

    update = fetch_records_node(state, Runtime(context=context))

    assert update == {
        "attempts": [],
        "status": "escalated",
        "failed_stage": "fetch_records",
        "failure_reason": "fetch_records failed: missing_input",
    }
