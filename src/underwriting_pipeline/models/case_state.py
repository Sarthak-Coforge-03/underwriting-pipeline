"""The case record: the LangGraph state shared by every step of the pipeline."""

import operator
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from underwriting_pipeline.models.applicant import Applicant
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.models.decision import Decision
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.models.risk import Risk
from underwriting_pipeline.records.models import BorrowerRecords
from underwriting_pipeline.submissions.models import Submission

CaseStatus = Literal["in_progress", "completed", "escalated"]


class CaseState(BaseModel):
    """One case's record as it moves through the graph; each step reads what it needs and adds its part.

    Not frozen, because LangGraph merges each node's update into it. extra="forbid" only
    guards direct construction; LangGraph silently drops a node's misspelled update key.

    Attributes:
        case_id: the case's ID, e.g. "MI-003".
        status: "in_progress" while running, then "completed" or "escalated".
        report_text: the underwriter's report, exactly as submitted.
        started_at: when the run started (UTC).
        finished_at: when the run finished (UTC); None while it's running.
        applicant: intake's result; None until intake has run.
        borrower_records: the borrower's three records; None until fetch_records has run.
        enrichment: enrichment's result; None until enrichment has run.
        risk: risk scoring's result; None until risk_scoring has run.
        decision: the outcome for the lender; None until recommendation has run.
        approve_blockers: what the lab rules say stops an approve, set by decision_check
            whatever the outcome, so a human handling a refer sees them; empty until then.
        failed_stage: the step that escalated the case, e.g. "risk_scoring"; None if none did.
        failure_reason: why it escalated, e.g. "risk_scoring failed after 3 attempts:
            timeout"; None if it didn't.
        attempts: one trace record per agent attempt, failed or not, in the order they ran.
    """

    model_config = ConfigDict(extra="forbid")

    case_id: str
    status: CaseStatus
    report_text: str
    started_at: datetime
    finished_at: datetime | None = None
    applicant: Applicant | None = None
    borrower_records: BorrowerRecords | None = None
    enrichment: Enrichment | None = None
    risk: Risk | None = None
    decision: Decision | None = None
    approve_blockers: list[str] = Field(default_factory=list)
    failed_stage: str | None = None
    failure_reason: str | None = None
    # operator.add is LangGraph's reducer: a node returns only its new records,
    # and LangGraph appends them instead of replacing the list.
    attempts: Annotated[list[AttemptRecord], operator.add] = Field(default_factory=list)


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
