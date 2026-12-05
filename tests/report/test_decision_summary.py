from datetime import UTC, datetime

import pytest

from underwriting_pipeline.models.case_state import CaseState
from underwriting_pipeline.models.decision import Decision
from underwriting_pipeline.report.decision_summary import format_decision

CASE_STARTED_AT = datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC)
ESCALATION_REASON = "risk_scoring failed after 3 attempts: timeout"


@pytest.mark.parametrize(
    ("case_update", "expected_text"),
    [
        pytest.param(
            {
                "status": "escalated",
                "failed_stage": "risk_scoring",
                "failure_reason": ESCALATION_REASON,
                "decision": Decision(
                    outcome="refer",
                    reasons=[ESCALATION_REASON, "dti is in the refer zone"],
                    premium_tier=None,
                    decided_by="code_escalation",
                ),
            },
            "Decision: REFER (set by code_escalation)\n"
            "Failed stage: risk_scoring\n"
            "Reasons:\n"
            f"  - {ESCALATION_REASON}\n"
            "  - dti is in the refer zone",
            id="escalated",
        ),
        pytest.param(
            {
                "status": "completed",
                "decision": Decision(
                    outcome="approve",
                    reasons=["All metrics in the approve zone"],
                    premium_tier="standard",
                    decided_by="llm",
                ),
            },
            "Decision: APPROVE, premium standard (set by llm)\n"
            "Reasons:\n"
            "  - All metrics in the approve zone",
            id="llm_approve",
        ),
    ],
)
def test_format_decision(case_update: dict[str, object], expected_text: str) -> None:
    """Outcome and who set it, the failed stage only when escalated, then each reason."""
    final_state = CaseState(
        case_id="MI-003",
        status="in_progress",
        report_text="Hi team, ...",
        started_at=CASE_STARTED_AT,
    ).model_copy(update=case_update)

    decision_text = format_decision(final_state)

    assert decision_text == expected_text
