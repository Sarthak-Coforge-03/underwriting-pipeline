from datetime import UTC, datetime, timedelta

from tests.fakes import ScriptedLlmAdapter, TickingClock
from tests.samples import (
    REPORT_TEXT_MI003,
    build_b1003_records_service,
    build_mi003_details,
    build_mi003_extraction,
)
from underwriting_pipeline.graph.build import run_case
from underwriting_pipeline.graph.context import PipelineContext
from underwriting_pipeline.models.applicant import IntakeExtraction
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.enrichment import EnrichmentFindings
from underwriting_pipeline.submissions.models import Submission

RUN_STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
CLOCK_STEP = timedelta(seconds=1)


def _run_mi003_case() -> CaseState:
    """Run MI-003 through the graph with scripted LLM replies and B-1003's in-memory records.

    Returns:
        The final CaseState.
    """
    llm = ScriptedLlmAdapter(
        {
            IntakeExtraction: build_mi003_extraction(build_mi003_details()),
            EnrichmentFindings: EnrichmentFindings(discrepancies=[], new_data=[]),
        }
    )
    context = PipelineContext(
        llm=llm,
        borrower_records_service=build_b1003_records_service(),
        get_current_time=TickingClock(RUN_STARTED_AT, CLOCK_STEP),
    )
    submission = Submission(case_id="MI-003", report_text=REPORT_TEXT_MI003)
    return run_case(submission, context)


def test_run_case_mi003_completes_with_each_step_handing_on_through_state() -> None:
    """MI-003 ends completed; enrichment used the records fetched for intake's B-1003 (92,000)."""
    final_state = _run_mi003_case()

    assert {
        "status": final_state.status,
        "borrower_id": final_state.applicant.details.borrower_id.value,
        "verified_income": final_state.enrichment.verified.annual_income,
        "is_finished": final_state.finished_at is not None,
    } == {
        "status": "completed",
        "borrower_id": "B-1003",
        "verified_income": 92000,
        "is_finished": True,
    }


def test_run_case_mi003_records_one_attempt_per_agent_in_order() -> None:
    """The trace holds one record for intake, then one for enrichment; fetch_records adds none."""
    final_state = _run_mi003_case()

    attempt_stages = [attempt.stage for attempt in final_state.attempts]
    assert attempt_stages == ["intake", "enrichment"]
