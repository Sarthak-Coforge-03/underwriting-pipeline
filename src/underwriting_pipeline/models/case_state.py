"""The case record: the LangGraph state shared by every step of the pipeline (plan.md §4)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.submissions.models import Submission

CaseStatus = Literal["in_progress", "completed", "escalated"]


class CaseState(BaseModel):
    """One case's record as it moves through the graph; each step reads what it needs and adds its part.

    Not frozen, because LangGraph merges each node's update into it. extra="forbid",
    so a node writing a misspelled field fails instead of being silently ignored.
    Agent outputs (applicant, enrichment, risk, decision) and attempts are added
    with the agents that produce them.

    Attributes:
        case_id: the case's ID, e.g. "MI-003".
        status: "in_progress" while running, then "completed" or "escalated".
        report_text: the underwriter's report, exactly as submitted.
        started_at: when the run started (UTC).
        finished_at: when the run finished (UTC); None while it's running.
    """

    model_config = ConfigDict(extra="forbid")

    case_id: str
    status: CaseStatus
    report_text: str
    started_at: datetime
    finished_at: datetime | None = None


def start_case(submission: Submission, started_at: datetime) -> CaseState:
    """Build the initial case record for a submission, ready to enter the graph.

    Args:
        submission: the checked submission, e.g. from SubmissionService.get_submission.
        started_at: when the run starts; the caller passes datetime.now(UTC), tests a fixed time.

    Returns:
        A CaseState with status "in_progress", the submission's case_id and report_text,
        and finished_at None.
    """
    return CaseState(
        case_id=submission.case_id,
        status="in_progress",
        report_text=submission.report_text,
        started_at=started_at,
    )
