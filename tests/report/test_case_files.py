from datetime import UTC, datetime
from pathlib import Path

from tests.samples import build_mi003_attempts
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.report.case_files import write_case_files


def test_trace_file_holds_each_attempt_as_one_json_line(tmp_path: Path) -> None:
    """MI-003's two attempts are written to traces/MI-003.jsonl and read back unchanged."""
    final_state = CaseState(
        case_id="MI-003",
        status="completed",
        report_text="Hi team, ...",
        started_at=datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC),
        attempts=build_mi003_attempts(),
    )

    case_files = write_case_files(
        final_state,
        cases_dir=tmp_path / "cases",
        traces_dir=tmp_path / "traces",
    )

    trace_lines = case_files["trace_file"].read_text().splitlines()
    read_back_attempts = [
        AttemptRecord.model_validate_json(line) for line in trace_lines
    ]
    assert read_back_attempts == final_state.attempts
