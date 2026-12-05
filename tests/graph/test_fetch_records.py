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
from underwriting_pipeline.models.applicant import (
    Applicant,
    ApplicantDetails,
    IntakeFlag,
    IntakeFlags,
)
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.evidence import TextEvidence

STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
NO_FLAGS = IntakeFlags(missing_required_fields=[], conflicts=[], pending_documents=[])


def _build_state(details: ApplicantDetails, flags: IntakeFlags) -> CaseState:
    """MI-003 after intake, with the given applicant details and flags.

    Args:
        details: the applicant details intake extracted.
        flags: intake's flags for them.

    Returns:
        An in-progress CaseState holding that applicant.
    """
    return CaseState(
        case_id="MI-003",
        status="in_progress",
        report_text=REPORT_TEXT_MI003,
        started_at=STARTED_AT,
        applicant=Applicant(details=details, flags=flags),
    )


def _build_context(details: ApplicantDetails) -> PipelineContext:
    """A context with B-1003's in-memory records and fakes for everything else.

    Args:
        details: used only to build the fake LLM's canned reply; fetch_records never calls it.

    Returns:
        A PipelineContext with a fixed clock, a no-op tracer and a recording sleep.
    """
    return PipelineContext(
        llm=FakeLlmAdapter(build_mi003_extraction(details)),
        borrower_records_service=build_b1003_records_service(),
        get_current_time=lambda: STARTED_AT,
        tracer=NoOpTracer(),
        sleep=RecordingSleep(),
    )


def test_fetch_records_node_missing_borrower_id_escalates() -> None:
    """An applicant whose borrower_id is null can't have records looked up, so the case escalates."""
    details = build_mi003_details().model_copy(update={"borrower_id": None})
    missing_borrower_id_flag = IntakeFlag(item_id="F1", description="borrower_id")
    flags = IntakeFlags(
        missing_required_fields=[missing_borrower_id_flag],
        conflicts=[],
        pending_documents=[],
    )
    state = _build_state(details, flags)

    update = fetch_records_node(state, Runtime(context=_build_context(details)))

    assert update == {
        "attempts": [],
        "status": "escalated",
        "failed_stage": "fetch_records",
        "failure_reason": "fetch_records failed: missing_input",
    }


def test_fetch_records_node_malformed_borrower_id_escalates() -> None:
    """A borrower_id of "B/1004" is refused by the record lookup, so the case escalates, not crashes."""
    malformed_borrower_id = TextEvidence(quote="Borrower ID: B/1004", value="B/1004")
    details = build_mi003_details().model_copy(
        update={"borrower_id": malformed_borrower_id}
    )
    state = _build_state(details, NO_FLAGS)

    update = fetch_records_node(state, Runtime(context=_build_context(details)))

    assert update == {
        "attempts": [],
        "status": "escalated",
        "failed_stage": "fetch_records",
        "failure_reason": "fetch_records failed: invalid_input",
    }
