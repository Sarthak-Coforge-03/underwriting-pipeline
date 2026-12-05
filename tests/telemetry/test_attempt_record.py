from datetime import UTC, datetime, timedelta

import pytest
from pydantic import BaseModel

from underwriting_pipeline.data_access.errors import RecordNotFound
from underwriting_pipeline.graph.errors import MissingBorrowerId
from underwriting_pipeline.llm.errors import (
    InvalidAgentOutput,
    LlmRequestRejected,
    LlmTimeout,
    LlmUnavailable,
)
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.attempt import AttemptOutcome
from underwriting_pipeline.rules.errors import MissingRiskInput
from underwriting_pipeline.telemetry.attempt_record import (
    build_attempt_record,
    build_failed_attempt_record,
    describe_failure,
)

STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
FINISHED_AT = STARTED_AT + timedelta(seconds=1.5)


class SampleOutput(BaseModel):
    """A minimal agent output, standing in for Applicant or Enrichment."""

    summary: str


def test_build_attempt_record_computes_duration_tokens_and_cost() -> None:
    """A 1.5 s first intake attempt on the fast deployment using 1,200 / 900 tokens: 1500 ms, $0.0456, ok."""
    agent_result = AgentResult[SampleOutput](
        output=SampleOutput(summary="ok"),
        model="claude-opus-5-5-fast",
        input_tokens=1200,
        output_tokens=900,
    )

    attempt_record = build_attempt_record(
        case_id="MI-003",
        stage="intake",
        attempt_number=1,
        started_at=STARTED_AT,
        finished_at=FINISHED_AT,
        agent_input={"report_text": "Hi team, ..."},
        agent_result=agent_result,
    )

    assert attempt_record.model_dump() == {
        "case_id": "MI-003",
        "stage": "intake",
        "attempt_number": 1,
        "outcome": "ok",
        "error": None,
        "started_at": STARTED_AT,
        "duration_ms": 1500,
        "agent_input": {"report_text": "Hi team, ..."},
        "agent_output": {"summary": "ok"},
        "model": "claude-opus-5-5-fast",
        "input_tokens": 1200,
        "output_tokens": 900,
        "cost_usd": 0.0456,
    }


def test_build_failed_attempt_record_has_outcome_and_no_output_or_cost() -> None:
    """A 1.5 s second risk_scoring attempt that timed out: outcome timeout, no model, 0 tokens, $0."""
    error = LlmTimeout("risk_scoring", "timed out after 60s")

    attempt_record = build_failed_attempt_record(
        case_id="MI-003",
        stage="risk_scoring",
        attempt_number=2,
        started_at=STARTED_AT,
        finished_at=FINISHED_AT,
        agent_input={"applicant": {}},
        error=error,
    )

    assert attempt_record.model_dump() == {
        "case_id": "MI-003",
        "stage": "risk_scoring",
        "attempt_number": 2,
        "outcome": "timeout",
        "error": "risk_scoring: timed out after 60s",
        "started_at": STARTED_AT,
        "duration_ms": 1500,
        "agent_input": {"applicant": {}},
        "agent_output": {},
        "model": None,
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


@pytest.mark.parametrize(
    ("error", "expected_outcome"),
    [
        pytest.param(LlmTimeout("risk_scoring", "timed out"), "timeout", id="timeout"),
        pytest.param(
            LlmUnavailable("intake", "429 rate limited"),
            "unavailable",
            id="unavailable",
        ),
        pytest.param(
            LlmRequestRejected("intake", "400 bad request"), "rejected", id="rejected"
        ),
        pytest.param(
            InvalidAgentOutput("risk_scoring", "cites unknown item D9"),
            "invalid_output",
            id="invalid_output",
        ),
        pytest.param(
            RecordNotFound("CreditReport", "B-9999"),
            "record_not_found",
            id="record_not_found",
        ),
        pytest.param(
            MissingRiskInput("loan_amount"), "missing_input", id="missing_risk_input"
        ),
        pytest.param(
            MissingBorrowerId("fetch_records"),
            "missing_input",
            id="missing_borrower_id",
        ),
    ],
)
def test_describe_failure(error: Exception, expected_outcome: AttemptOutcome) -> None:
    """Each step error maps to its trace outcome, e.g. LlmTimeout to "timeout"."""
    outcome = describe_failure(error)

    assert outcome == expected_outcome


def test_describe_failure_unknown_error_raises_type_error() -> None:
    """An error no step is expected to raise, e.g. KeyError, isn't silently labelled."""
    with pytest.raises(TypeError):
        describe_failure(KeyError("surprise"))
