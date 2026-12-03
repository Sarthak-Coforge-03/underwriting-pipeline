from pathlib import Path

import pytest

from underwriting_pipeline.submissions.errors import InvalidSubmission
from underwriting_pipeline.submissions.repository import TextFileSubmissionRepository
from underwriting_pipeline.submissions.service import (
    MAX_REPORT_BYTES,
    SubmissionService,
)


def _build_service_with_report(folder: Path, report_text: str) -> SubmissionService:
    """Write report_text as <folder>/MI-002.txt and build a service over the folder.

    Args:
        folder: existing folder to write the report into.
        report_text: the report's full text.

    Returns:
        A SubmissionService whose only case is MI-002.
    """
    (folder / "MI-002.txt").write_text(report_text, encoding="utf-8")
    return SubmissionService(TextFileSubmissionRepository(folder))


def test_submission_service_get_blank_report_raises_invalid_submission(
    tmp_path: Path,
) -> None:
    """A report of only spaces and newlines is refused before the pipeline starts."""
    service = _build_service_with_report(tmp_path, "  \n\n  ")

    with pytest.raises(InvalidSubmission):
        service.get_submission("MI-002")


def test_submission_service_get_report_over_limit_raises_invalid_submission(
    tmp_path: Path,
) -> None:
    """A report one byte over 50 KB (51,201 bytes) is refused."""
    service = _build_service_with_report(tmp_path, "a" * (MAX_REPORT_BYTES + 1))

    with pytest.raises(InvalidSubmission):
        service.get_submission("MI-002")


def test_submission_service_get_report_at_limit_returns_submission(
    tmp_path: Path,
) -> None:
    """A report of exactly 50 KB (51,200 bytes) is allowed: the limit is inclusive."""
    report_text = "a" * MAX_REPORT_BYTES
    service = _build_service_with_report(tmp_path, report_text)

    submission = service.get_submission("MI-002")

    assert submission.report_text == report_text
