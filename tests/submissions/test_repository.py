from pathlib import Path

import pytest

from underwriting_pipeline.data_access.errors import RecordNotFound
from underwriting_pipeline.submissions.errors import InvalidSubmission
from underwriting_pipeline.submissions.models import Submission
from underwriting_pipeline.submissions.repository import TextFileSubmissionRepository

REPORT_TEXT_MI002 = (
    "MI submission - Acme Home Loans - uw: K. Brandt - 11/20/26\n"
    "borr Tom Becker, ID B-1002\n"
    "price 310,000 / loan 300,700 (3% dn) / 30 yr / PITI 2,150\n"
)


@pytest.mark.parametrize("report_file_suffix", [".txt", ".md"])
def test_submission_repository_get_reads_report_file_with_either_suffix(
    tmp_path: Path, report_file_suffix: str
) -> None:
    """get("MI-002") finds MI-002.txt or MI-002.md and returns its text unchanged."""
    (tmp_path / f"MI-002{report_file_suffix}").write_text(REPORT_TEXT_MI002)
    repository = TextFileSubmissionRepository(tmp_path)

    submission = repository.get("MI-002")

    assert submission == Submission(case_id="MI-002", report_text=REPORT_TEXT_MI002)


def test_submission_repository_get_without_report_file_raises_record_not_found(
    tmp_path: Path,
) -> None:
    """get("MI-404") with no MI-404.txt or .md in the folder raises RecordNotFound."""
    repository = TextFileSubmissionRepository(tmp_path)

    with pytest.raises(RecordNotFound):
        repository.get("MI-404")


def test_submission_repository_get_with_both_txt_and_md_raises_invalid_submission(
    tmp_path: Path,
) -> None:
    """MI-002.txt and MI-002.md both present is refused, not one picked silently."""
    (tmp_path / "MI-002.txt").write_text(REPORT_TEXT_MI002)
    (tmp_path / "MI-002.md").write_text(REPORT_TEXT_MI002)
    repository = TextFileSubmissionRepository(tmp_path)

    with pytest.raises(InvalidSubmission):
        repository.get("MI-002")


def test_submission_repository_list_case_ids_returns_report_ids_sorted(
    tmp_path: Path,
) -> None:
    """MI-003.md, MI-001.txt and notes.json give ["MI-001", "MI-003"]: reports only, sorted."""
    (tmp_path / "MI-003.md").write_text(REPORT_TEXT_MI002)
    (tmp_path / "MI-001.txt").write_text(REPORT_TEXT_MI002)
    (tmp_path / "notes.json").write_text("{}")
    repository = TextFileSubmissionRepository(tmp_path)

    case_ids = repository.list_case_ids()

    assert case_ids == ["MI-001", "MI-003"]
