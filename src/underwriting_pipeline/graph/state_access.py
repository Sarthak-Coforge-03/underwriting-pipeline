"""Read earlier steps' results from CaseState, with a clear error if a step hasn't run."""

from underwriting_pipeline.models.applicant import Applicant
from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Decision
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.models.risk import Risk
from underwriting_pipeline.records.models import BorrowerRecords


def require_applicant(state: CaseState) -> Applicant:
    """Return intake's applicant, which every later node depends on.

    Args:
        state: the case so far.

    Returns:
        The stored Applicant.

    Raises:
        ValueError: if intake hasn't stored one; the graph order prevents this.
    """
    if state.applicant is None:
        raise ValueError(f"{state.case_id}: no applicant; intake must run first")
    return state.applicant


def require_borrower_records(state: CaseState) -> BorrowerRecords:
    """Return the records fetch_records stored, which enrichment depends on.

    Args:
        state: the case so far.

    Returns:
        The stored BorrowerRecords.

    Raises:
        ValueError: if fetch_records hasn't stored them; the graph order prevents this.
    """
    if state.borrower_records is None:
        raise ValueError(
            f"{state.case_id}: no borrower records; fetch_records must run first"
        )
    return state.borrower_records


def require_enrichment(state: CaseState) -> Enrichment:
    """Return enrichment's result, which risk scoring depends on.

    Args:
        state: the case so far.

    Returns:
        The stored Enrichment.

    Raises:
        ValueError: if enrichment hasn't stored one; the graph order prevents this.
    """
    if state.enrichment is None:
        raise ValueError(f"{state.case_id}: no enrichment; enrichment must run first")
    return state.enrichment


def require_risk(state: CaseState) -> Risk:
    """Return risk scoring's result, which recommendation depends on.

    Args:
        state: the case so far.

    Returns:
        The stored Risk.

    Raises:
        ValueError: if risk_scoring hasn't stored one; the graph order prevents this.
    """
    if state.risk is None:
        raise ValueError(f"{state.case_id}: no risk; risk_scoring must run first")
    return state.risk


def require_decision(state: CaseState) -> Decision:
    """Return the recommendation's decision, which decision_check checks.

    Args:
        state: the case so far.

    Returns:
        The stored Decision.

    Raises:
        ValueError: if recommendation hasn't stored one; the graph order prevents this.
    """
    if state.decision is None:
        raise ValueError(f"{state.case_id}: no decision; recommendation must run first")
    return state.decision


def require_failure_reason(state: CaseState) -> str:
    """Return why the case escalated, which the escalate step puts first in its reasons.

    Args:
        state: the escalated case.

    Returns:
        The stored failure reason, e.g. "risk_scoring failed after 3 attempts: timeout".

    Raises:
        ValueError: if no step stored one; only an escalated update routes here.
    """
    if state.failure_reason is None:
        raise ValueError(f"{state.case_id}: no failure_reason; nothing escalated")
    return state.failure_reason
