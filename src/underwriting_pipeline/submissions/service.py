"""The submission service: what the CLI calls to get a case's report, checked and ready."""

from underwriting_pipeline.submissions.errors import InvalidSubmission
from underwriting_pipeline.submissions.models import Submission
from underwriting_pipeline.submissions.repository import TextFileSubmissionRepository

# 50 KB, counted in UTF-8 bytes. Real reports are a few KB; anything far larger is
# likely the wrong file, and would only burn tokens.
MAX_REPORT_BYTES = 50 * 1024


class SubmissionService:
    """Gets underwriter reports and refuses ones the pipeline can't use.

    Attributes:
        repository: where the report files are stored.
    """

    def __init__(self, repository: TextFileSubmissionRepository) -> None:
        """Set the storage to read from.

        Args:
            repository: report file storage; a TextFileSubmissionRepository, since it
                also lists the cases.
        """
        self.repository = repository

    def get_submission(self, case_id: str) -> Submission:
        """Return the case's report, checked before the pipeline starts.

        Args:
            case_id: the case's ID, e.g. "MI-003".

        Returns:
            The case's Submission, with its text unchanged.

        Raises:
            InvalidRecordId: if case_id has characters other than letters, digits and "-".
            RecordNotFound: if the case has no report file.
            InvalidSubmission: if the report is ambiguous (.txt and .md), blank, or over
                MAX_REPORT_BYTES.
        """
        submission = self.repository.get(case_id)
        _check_report_text(submission)
        return submission

    def list_case_ids(self) -> list[str]:
        """List every case with a report file, e.g. for run-all.

        Returns:
            Case IDs, sorted, e.g. ["MI-001", "MI-002", "MI-003"].
        """
        return self.repository.list_case_ids()


def _check_report_text(submission: Submission) -> None:
    """Refuse a report that is blank or larger than MAX_REPORT_BYTES.

    Args:
        submission: the submission to check.

    Raises:
        InvalidSubmission: if the text is only whitespace, or over MAX_REPORT_BYTES in UTF-8.
    """
    if not submission.report_text.strip():
        raise InvalidSubmission(submission.case_id, "the report is empty")
    report_bytes = len(submission.report_text.encode("utf-8"))
    if report_bytes > MAX_REPORT_BYTES:
        raise InvalidSubmission(
            submission.case_id,
            f"the report is {report_bytes} bytes; the limit is {MAX_REPORT_BYTES}",
        )
