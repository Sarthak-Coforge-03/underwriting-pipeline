"""recommendation_agent: Claude proposes the outcome and its reasons; code sets the premium tier."""

import json
from pathlib import Path

from underwriting_pipeline.agents.open_items import collect_open_items
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import Applicant
from underwriting_pipeline.models.decision import (
    Decision,
    Outcome,
    PremiumTier,
    RecommendationFindings,
)
from underwriting_pipeline.models.enrichment import Enrichment
from underwriting_pipeline.models.risk import Risk, RiskTier
from underwriting_pipeline.rules.premium import assign_premium_tier

STAGE = "recommendation"
PROMPT_FILE = Path(__file__).parent / "prompts" / "recommendation.md"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
JSON_INDENT = 2
APPROVE_OUTCOME: Outcome = "approve"


def recommendation_agent(
    applicant: Applicant,
    enrichment: Enrichment,
    risk: Risk,
    llm: LlmAdapter,
) -> AgentResult[Decision]:
    """Have Claude weigh the risk and open items against the lab rules and propose an outcome.

    Only the schema is checked here; decision_check, a separate step, catches an approve
    the rules don't allow.

    Args:
        applicant: intake's result; its flags F1… are sent.
        enrichment: enrichment's result; its discrepancies D1… and new data N1… are sent.
        risk: risk scoring's result: metrics, zones, signals and scorecard.
        llm: the adapter to call, real (Foundry) or a test fake.

    Returns:
        AgentResult whose output is the Decision (outcome, reasons, premium tier on an
        approve, decided_by "llm"), plus the call's model and token counts.

    Raises:
        InvalidAgentOutput, LlmTimeout, LlmUnavailable, LlmRequestRejected: from the adapter.
    """
    request = _build_request(applicant, enrichment, risk)
    llm_result = llm.generate_structured(request)
    findings = llm_result.parsed
    decision = Decision(
        outcome=findings.outcome,
        reasons=findings.reasons,
        premium_tier=_set_premium_tier(findings.outcome, risk.scorecard.tier),
        decided_by="llm",
    )
    return AgentResult[Decision](
        output=decision,
        model=llm_result.model,
        input_tokens=llm_result.input_tokens,
        output_tokens=llm_result.output_tokens,
    )


def _build_request(
    applicant: Applicant, enrichment: Enrichment, risk: Risk
) -> LlmRequest[RecommendationFindings]:
    """Put the risk result and the open items in tags, so the model reads them as data.

    Args:
        applicant: intake's result; gives the flags.
        enrichment: enrichment's result; gives the discrepancies and new data.
        risk: risk scoring's result.

    Returns:
        A request for RecommendationFindings with the recommendation system prompt.
    """
    risk_json = risk.model_dump_json(indent=JSON_INDENT)
    open_items = collect_open_items(applicant.flags, enrichment)
    open_items_json = json.dumps(open_items, indent=JSON_INDENT)
    user_content = (
        f"<risk>\n{risk_json}\n</risk>\n\n"
        f"<open_items>\n{open_items_json}\n</open_items>"
    )
    return LlmRequest[RecommendationFindings](
        stage=STAGE,
        system_prompt=SYSTEM_PROMPT,
        user_content=user_content,
        output_model=RecommendationFindings,
    )


def _set_premium_tier(outcome: Outcome, risk_tier: RiskTier) -> PremiumTier | None:
    """Price an approval from the risk tier; other outcomes carry no premium.

    Args:
        outcome: Claude's outcome.
        risk_tier: the scorecard's tier.

    Returns:
        The premium tier for an approve, e.g. "elevated" for a moderate risk; else None.
    """
    if outcome == APPROVE_OUTCOME:
        return assign_premium_tier(risk_tier)
    return None
