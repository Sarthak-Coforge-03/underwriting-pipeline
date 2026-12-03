from datetime import UTC, datetime

from underwriting_pipeline.models.case_state import CaseState, start_case
from underwriting_pipeline.submissions.models import Submission

REPORT_TEXT_MI002 = (
    "MI submission - Acme Home Loans - uw: K. Brandt - 11/20/26\n"
    "borr Tom Becker, ID B-1002\n"
)
STARTED_AT = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)


def test_start_case_from_submission_returns_in_progress_state() -> None:
    """start_case on MI-002 gives an in-progress case with the report text unchanged and no finish time."""
    submission = Submission(case_id="MI-002", report_text=REPORT_TEXT_MI002)

    case_state = start_case(submission, started_at=STARTED_AT)

    assert case_state == CaseState(
        case_id="MI-002",
        status="in_progress",
        report_text=REPORT_TEXT_MI002,
        started_at=STARTED_AT,
        finished_at=None,
    )
