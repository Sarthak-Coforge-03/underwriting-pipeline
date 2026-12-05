from datetime import UTC, datetime

import pytest

from underwriting_pipeline.data_access.errors import RecordNotFound
from underwriting_pipeline.graph.escalation import build_escalation_update
from underwriting_pipeline.llm.errors import LlmRequestRejected, LlmTimeout
from underwriting_pipeline.models.attempt import AttemptRecord
from underwriting_pipeline.telemetry.attempt_record import build_failed_attempt_record

STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)


def _build_failed_attempts(
    stage: str, error: Exception, attempt_count: int
) -> list[AttemptRecord]:
    """A stage's failed attempts, all raising the same error.

    Args:
        stage: the stage that failed, e.g. "risk_scoring".
        error: what each attempt raised.
        attempt_count: how many attempts failed; 0 for a code step like fetch_records.

    Returns:
        One failed AttemptRecord per attempt, numbered from 1.
    """
    attempt_records = []
    for attempt_number in range(1, attempt_count + 1):
        attempt_records.append(
            build_failed_attempt_record(
                case_id="MI-003",
                stage=stage,
                attempt_number=attempt_number,
                started_at=STARTED_AT,
                finished_at=STARTED_AT,
                agent_input={},
                error=error,
            )
        )
    return attempt_records


@pytest.mark.parametrize(
    ("stage", "error", "attempt_count", "expected_reason"),
    [
        pytest.param(
            "risk_scoring",
            LlmTimeout("risk_scoring", "timed out"),
            3,
            "risk_scoring failed after 3 attempts: timeout",
            id="retries_used_up",
        ),
        pytest.param(
            "risk_scoring",
            LlmRequestRejected("risk_scoring", "400 bad request"),
            1,
            "risk_scoring failed after 1 attempt: rejected",
            id="not_retryable",
        ),
        pytest.param(
            "fetch_records",
            RecordNotFound("CreditReport", "B-9999"),
            0,
            "fetch_records failed: record_not_found",
            id="code_step_without_attempts",
        ),
    ],
)
def test_build_escalation_update(
    stage: str, error: Exception, attempt_count: int, expected_reason: str
) -> None:
    """The update escalates the case, names the stage, and keeps every failed attempt."""
    attempt_records = _build_failed_attempts(stage, error, attempt_count)

    update = build_escalation_update(stage, attempt_records, error)

    assert update == {
        "attempts": attempt_records,
        "status": "escalated",
        "failed_stage": stage,
        "failure_reason": expected_reason,
    }
