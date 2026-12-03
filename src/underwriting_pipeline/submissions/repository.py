"""Repository over a folder of report files, one <case_id>.txt or <case_id>.md per case."""

from pathlib import Path

from underwriting_pipeline.data_access.repositories.base import Repository
from underwriting_pipeline.submissions.errors import InvalidSubmission
from underwriting_pipeline.submissions.models import Submission

REPORT_FILE_SUFFIXES = (".txt", ".md")


class TextFileSubmissionRepository(Repository[Submission]):
    """Reads each case's report from <folder>/<case_id>.txt or <folder>/<case_id>.md.

    Attributes:
        folder: the folder holding the report files.
    """

    def __init__(self, folder: Path) -> None:
        """Set where the report files are.

        Args:
            folder: folder of <case_id>.txt / <case_id>.md files.
        """
        super().__init__(Submission)
        self.folder = folder

    def _find(self, case_id: str) -> Submission | None:
        """Read the case's report file into a Submission.

        Args:
            case_id: a case ID already checked by Repository.get, e.g. "MI-003".

        Returns:
            The Submission with the file's text unchanged, or None if no report file exists.

        Raises:
            InvalidSubmission: if both a .txt and a .md file exist for the case.
        """
        report_files = self._find_report_files(case_id)
        if not report_files:
            return None
        if len(report_files) > 1:
            file_names = " and ".join(report_file.name for report_file in report_files)
            raise InvalidSubmission(case_id, f"both {file_names} exist; keep one")
        report_text = report_files[0].read_text(encoding="utf-8")
        return Submission(case_id=case_id, report_text=report_text)

    def _find_report_files(self, case_id: str) -> list[Path]:
        """List the case's report files that exist, one per allowed suffix at most.

        Args:
            case_id: the case's ID, e.g. "MI-003".

        Returns:
            The existing files among <case_id>.txt and <case_id>.md; empty if neither exists.
        """
        candidate_files = [
            self.folder / f"{case_id}{suffix}" for suffix in REPORT_FILE_SUFFIXES
        ]
        return [
            candidate_file
            for candidate_file in candidate_files
            if candidate_file.is_file()
        ]

    def list_case_ids(self) -> list[str]:
        """List every case that has a report file in the folder, e.g. for run-all.

        Returns:
            Case IDs (file names without suffix), sorted, each listed once even if it
            has both a .txt and a .md file; get() then reports that case as invalid.
        """
        case_ids = set()
        for folder_entry in self.folder.iterdir():
            if folder_entry.is_file() and folder_entry.suffix in REPORT_FILE_SUFFIXES:
                case_ids.add(folder_entry.stem)
        return sorted(case_ids)
