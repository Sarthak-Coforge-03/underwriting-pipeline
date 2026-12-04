from datetime import UTC, datetime, timedelta

from pydantic import BaseModel

from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.telemetry.attempt_record import build_attempt_record

STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
FINISHED_AT = STARTED_AT + timedelta(seconds=1.5)


class SampleOutput(BaseModel):
    """A minimal agent output, standing in for Applicant or Enrichment."""

    summary: str


def test_build_attempt_record_computes_duration_tokens_and_cost() -> None:
    """A 1.5 s intake step on the fast deployment using 1,200 / 900 tokens: 1500 ms, $0.0456."""
    agent_result = AgentResult[SampleOutput](
        output=SampleOutput(summary="ok"),
        model="claude-opus-5-5-fast",
        input_tokens=1200,
        output_tokens=900,
    )

    attempt_record = build_attempt_record(
        case_id="MI-003",
        stage="intake",
        started_at=STARTED_AT,
        finished_at=FINISHED_AT,
        agent_input={"report_text": "Hi team, ..."},
        agent_result=agent_result,
    )

    assert attempt_record.model_dump() == {
        "case_id": "MI-003",
        "stage": "intake",
        "started_at": STARTED_AT,
        "duration_ms": 1500,
        "agent_input": {"report_text": "Hi team, ..."},
        "agent_output": {"summary": "ok"},
        "model": "claude-opus-5-5-fast",
        "input_tokens": 1200,
        "output_tokens": 900,
        "cost_usd": 0.0456,
    }
