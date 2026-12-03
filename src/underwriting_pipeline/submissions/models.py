"""The submission model: one underwriter's report for one case."""

from underwriting_pipeline.data_access.models import RecordModel


class Submission(RecordModel):
    """An underwriter's free-text report asking for mortgage insurance on one loan.

    Attributes:
        case_id: the case's ID, taken from the file name, e.g. "MI-003".
        report_text: the report exactly as written; never trimmed or reformatted,
            because intake's evidence quotes must match it.
    """

    case_id: str
    report_text: str
