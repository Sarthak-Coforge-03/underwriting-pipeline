import pytest

from tests.fakes import FakeLlmAdapter
from tests.samples import (
    build_mi003_applicant,
    build_mi003_enrichment,
    build_mi003_risk,
)
from underwriting_pipeline.agents.recommendation import recommendation_agent
from underwriting_pipeline.config import get_settings
from underwriting_pipeline.llm.factory import build_llm_adapter
from underwriting_pipeline.llm.port import LlmAdapter
from underwriting_pipeline.models.decision import (
    Decision,
    Outcome,
    PremiumTier,
    RecommendationFindings,
)

SCRIPTED_REASONS = ["D1: stated income 120,000 vs verified 92,000"]


# ---------- fast: FakeLlmAdapter, no network ----------


@pytest.mark.parametrize(
    ("outcome", "expected_premium_tier"),
    [
        pytest.param("approve", "high", id="approve_priced_from_high_risk_tier"),
        pytest.param("refer", None, id="refer_has_no_premium_tier"),
    ],
)
def test_recommendation_agent_sets_premium_tier_only_on_approve(
    outcome: Outcome, expected_premium_tier: PremiumTier | None
) -> None:
    """Code prices an approve from MI-003's high risk tier ("high"); a refer gets no tier.

    The approve is scripted only to test pricing; decision_check, not this agent, blocks it.
    """
    findings = RecommendationFindings(outcome=outcome, reasons=SCRIPTED_REASONS)
    llm = FakeLlmAdapter(findings)

    decision = recommendation_agent(
        build_mi003_applicant(), build_mi003_enrichment(), build_mi003_risk(), llm
    ).output

    assert decision == Decision(
        outcome=outcome,
        reasons=SCRIPTED_REASONS,
        premium_tier=expected_premium_tier,
        decided_by="llm",
    )


# ---------- live: calls Claude on Foundry; run with `pytest -m slow` ----------


@pytest.fixture
def live_llm() -> LlmAdapter:
    """The real adapter from .env settings (LLM_PROVIDER, Foundry endpoint and key)."""
    return build_llm_adapter(get_settings())


@pytest.mark.slow
def test_recommendation_agent_live_mi003_refers(live_llm: LlmAdapter) -> None:
    """Claude reads MI-003 (credit and DTI in the refer zone, high-severity D1, pending F2): refer."""
    decision = recommendation_agent(
        build_mi003_applicant(), build_mi003_enrichment(), build_mi003_risk(), live_llm
    ).output

    assert decision.outcome == "refer"
