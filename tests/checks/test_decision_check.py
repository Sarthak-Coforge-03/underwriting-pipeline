import pytest

from tests.samples import (
    build_mi003_details,
    build_mi003_enrichment,
    build_mi003_risk,
)
from underwriting_pipeline.checks.decision_check import (
    find_approve_blockers,
    override_blocked_approve,
)
from underwriting_pipeline.models.applicant import Applicant, IntakeFlag, IntakeFlags
from underwriting_pipeline.models.decision import Decision
from underwriting_pipeline.models.enrichment import Enrichment, Severity
from underwriting_pipeline.models.risk import Risk, RiskZones

ALL_APPROVE_ZONES = RiskZones(
    credit_score="approve", dti="approve", ltv="approve", bankruptcy="approve"
)
MI003_ZONES = RiskZones(
    credit_score="refer", dti="refer", ltv="approve", bankruptcy="approve"
)
TENURE_CONFLICT = IntakeFlag(
    item_id="F1",
    description="Says 4 years at Northwind Logistics but also that Jordan switched "
    "jobs in August.",
)


def _build_applicant(
    missing_required_fields: list[IntakeFlag],
    conflicts: list[IntakeFlag],
    pending_documents: list[IntakeFlag],
) -> Applicant:
    """MI-003's details with the given flags.

    Args:
        missing_required_fields: missing-field flags, e.g. [F1 property_type].
        conflicts: conflict flags, e.g. [TENURE_CONFLICT].
        pending_documents: pending-document flags, e.g. [F2 Gift letter].

    Returns:
        An Applicant with build_mi003_details() and those flags.
    """
    flags = IntakeFlags(
        missing_required_fields=missing_required_fields,
        conflicts=conflicts,
        pending_documents=pending_documents,
    )
    return Applicant(details=build_mi003_details(), flags=flags)


def _build_enrichment(
    discrepancy_severity: Severity, new_data_severity: Severity
) -> Enrichment:
    """MI-003's enrichment with D1's and N1's severity set.

    Args:
        discrepancy_severity: D1's (income) severity.
        new_data_severity: N1's (inquiries) severity.

    Returns:
        build_mi003_enrichment() with those severities.
    """
    enrichment = build_mi003_enrichment()
    discrepancy = enrichment.discrepancies[0].model_copy(
        update={"severity": discrepancy_severity}
    )
    new_data_item = enrichment.new_data[0].model_copy(
        update={"severity": new_data_severity}
    )
    return enrichment.model_copy(
        update={"discrepancies": [discrepancy], "new_data": [new_data_item]}
    )


def _build_risk(zones: RiskZones) -> Risk:
    """MI-003's risk with the zones replaced.

    Args:
        zones: the zones to use.

    Returns:
        build_mi003_risk() with those zones.
    """
    return build_mi003_risk().model_copy(update={"zones": zones})


@pytest.mark.parametrize(
    ("applicant", "enrichment", "risk", "expected_blockers"),
    [
        pytest.param(
            _build_applicant([], [TENURE_CONFLICT], []),
            _build_enrichment("low", "medium"),
            _build_risk(ALL_APPROVE_ZONES),
            [],
            id="clear",
        ),
        pytest.param(
            _build_applicant([], [], []),
            _build_enrichment("low", "medium"),
            _build_risk(MI003_ZONES),
            ["credit_score is in the refer zone", "dti is in the refer zone"],
            id="refer_zones",
        ),
        pytest.param(
            _build_applicant(
                [IntakeFlag(item_id="F1", description="property_type")], [], []
            ),
            _build_enrichment("low", "medium"),
            _build_risk(ALL_APPROVE_ZONES),
            ["F1: required field property_type is missing"],
            id="missing_field",
        ),
        pytest.param(
            _build_applicant(
                [],
                [TENURE_CONFLICT],
                [IntakeFlag(item_id="F2", description="Gift letter")],
            ),
            _build_enrichment("low", "medium"),
            _build_risk(ALL_APPROVE_ZONES),
            ["F2: document pending: Gift letter"],
            id="pending_document",
        ),
        pytest.param(
            _build_applicant([], [], []),
            _build_enrichment("high", "high"),
            _build_risk(ALL_APPROVE_ZONES),
            [
                "D1: high-severity discrepancy in stated_annual_income",
                "N1: high-severity new data from credit_report",
            ],
            id="high_severity_items",
        ),
    ],
)
def test_find_approve_blockers(
    applicant: Applicant,
    enrichment: Enrichment,
    risk: Risk,
    expected_blockers: list[str],
) -> None:
    """Non-approve zones, missing fields, pending documents and high-severity items block; a conflict alone doesn't."""
    blockers = find_approve_blockers(applicant, enrichment, risk)

    assert blockers == expected_blockers


LLM_APPROVE = Decision(
    outcome="approve",
    reasons=["Every factor clears its approve zone."],
    premium_tier="standard",
    decided_by="llm",
)
LLM_REFER = Decision(
    outcome="refer",
    reasons=["Credit score 684 is in the refer zone (620–699)"],
    premium_tier=None,
    decided_by="llm",
)
MI003_BLOCKERS = ["credit_score is in the refer zone", "dti is in the refer zone"]


@pytest.mark.parametrize(
    ("decision", "blockers", "expected_decision"),
    [
        pytest.param(
            LLM_APPROVE,
            MI003_BLOCKERS,
            Decision(
                outcome="refer",
                reasons=MI003_BLOCKERS,
                premium_tier=None,
                decided_by="code_override",
            ),
            id="blocked_approve_becomes_refer",
        ),
        pytest.param(LLM_APPROVE, [], LLM_APPROVE, id="clear_approve_stands"),
        pytest.param(LLM_REFER, MI003_BLOCKERS, LLM_REFER, id="refer_stands"),
    ],
)
def test_override_blocked_approve(
    decision: Decision, blockers: list[str], expected_decision: Decision
) -> None:
    """Only an approve with blockers changes: to refer by code_override, the blockers as reasons."""
    checked_decision = override_blocked_approve(decision, blockers)

    assert checked_decision == expected_decision
