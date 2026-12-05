"""Lists what stops a case from being approved under the lab rules, whatever Claude recommends.

Reads only code-checked inputs, so it's an independent guard on the recommendation.
"""

from underwriting_pipeline.models.applicant import Applicant, IntakeFlags
from underwriting_pipeline.models.decision import Decision, Outcome
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.models.risk import Risk, RiskZones
from underwriting_pipeline.rules.zones import Zone

APPROVE_ZONE: Zone = "approve"
HIGH_SEVERITY = "high"
APPROVE_OUTCOME: Outcome = "approve"
# Code never declines on its own; a blocked approve goes to a human underwriter.
OVERRIDE_OUTCOME: Outcome = "refer"


def override_blocked_approve(decision: Decision, blockers: list[str]) -> Decision:
    """Turn an approve that has blockers into a refer by code; leave every other decision as is.

    Args:
        decision: the recommendation's decision.
        blockers: find_approve_blockers' reasons; empty if an approve may stand.

    Returns:
        A refer with the blockers as reasons, no premium tier and decided_by
        "code_override" if the approve was blocked; otherwise decision unchanged.
    """
    if decision.outcome != APPROVE_OUTCOME or not blockers:
        return decision
    return Decision(
        outcome=OVERRIDE_OUTCOME,
        reasons=blockers,
        premium_tier=None,
        decided_by="code_override",
    )


def find_approve_blockers(
    applicant: Applicant, enrichment: Enrichment, risk: Risk
) -> list[str]:
    """List every reason the case can't be approved; an intake conflict alone isn't one.

    Args:
        applicant: intake's result; its missing-field and pending-document flags block.
        enrichment: enrichment's result; its high-severity items block.
        risk: risk scoring's result; any factor outside the approve zone blocks.

    Returns:
        One reason per blocker, in order: zones, missing fields, pending documents,
        discrepancies, new data, e.g. ["credit_score is in the refer zone"]; empty if
        an approve may stand.
    """
    blockers = []
    blockers.extend(_find_zone_blockers(risk.zones))
    blockers.extend(_find_flag_blockers(applicant.flags))
    blockers.extend(_find_high_severity_blockers(enrichment))
    return blockers


def _find_zone_blockers(zones: RiskZones) -> list[str]:
    """Name each factor that isn't in the approve zone.

    Args:
        zones: the four factors' zones.

    Returns:
        e.g. ["credit_score is in the refer zone", "dti is in the refer zone"] for MI-003.
    """
    blockers = []
    for factor_name in RiskZones.model_fields:
        zone = getattr(zones, factor_name)
        if zone != APPROVE_ZONE:
            blockers.append(f"{factor_name} is in the {zone} zone")
    return blockers


def _find_flag_blockers(flags: IntakeFlags) -> list[str]:
    """Name each missing required field, then each pending document.

    Args:
        flags: intake's flags.

    Returns:
        e.g. ["F1: required field property_type is missing", "F2: document pending: Gift letter"].
    """
    blockers = []
    for flag in flags.missing_required_fields:
        blockers.append(f"{flag.item_id}: required field {flag.description} is missing")
    for flag in flags.pending_documents:
        blockers.append(f"{flag.item_id}: document pending: {flag.description}")
    return blockers


def _find_high_severity_blockers(enrichment: Enrichment) -> list[str]:
    """Name each high-severity discrepancy, then each high-severity new data item.

    Args:
        enrichment: enrichment's result.

    Returns:
        e.g. ["D1: high-severity discrepancy in stated_annual_income"].
    """
    blockers = []
    for discrepancy in enrichment.discrepancies:
        if discrepancy.severity == HIGH_SEVERITY:
            blockers.append(
                f"{discrepancy.item_id}: high-severity discrepancy in "
                f"{discrepancy.field_name}"
            )
    for new_data_item in enrichment.new_data:
        if new_data_item.severity == HIGH_SEVERITY:
            blockers.append(
                f"{new_data_item.item_id}: high-severity new data from "
                f"{new_data_item.source}"
            )
    return blockers
