import pytest

from tests.fakes import FakeLlmAdapter
from tests.samples import build_mi003_applicant, build_mi003_enrichment
from underwriting_pipeline.agents.risk_scoring import risk_scoring_agent
from underwriting_pipeline.config import get_settings
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.factory import build_llm_adapter
from underwriting_pipeline.llm.port import LlmAdapter
from underwriting_pipeline.models.risk import (
    RiskScorecard,
    RiskSignalFinding,
    RiskSignalFindings,
)


def _build_income_signal_findings(cited_item_id: str) -> RiskSignalFindings:
    """A reply with one income_overstated signal citing the given item.

    Args:
        cited_item_id: the item the signal cites, real ("D1") or made up ("D9").

    Returns:
        RiskSignalFindings with that single signal.
    """
    signal = RiskSignalFinding(
        signal_type="income_overstated",
        cited_item_ids=[cited_item_id],
        reason="Stated 120,000 a year against an employer-confirmed 92,000.",
    )
    return RiskSignalFindings(signals=[signal])


# ---------- fast: FakeLlmAdapter, no network ----------


def test_risk_scoring_agent_mi003_scores_zones_plus_signal() -> None:
    """MI-003's zones (40) plus income_overstated citing D1 (15) give 55, high."""
    llm = FakeLlmAdapter(_build_income_signal_findings("D1"))

    risk = risk_scoring_agent(
        build_mi003_applicant(), build_mi003_enrichment(), llm
    ).output

    assert risk.scorecard == RiskScorecard(
        zone_points=40, signal_points=15, score=55, tier="high"
    )


def test_risk_scoring_agent_unknown_cited_item_raises_invalid_agent_output() -> None:
    """A signal citing D9, which MI-003 doesn't have, fails the attempt."""
    llm = FakeLlmAdapter(_build_income_signal_findings("D9"))

    with pytest.raises(InvalidAgentOutput):
        risk_scoring_agent(build_mi003_applicant(), build_mi003_enrichment(), llm)


# ---------- live: calls Claude on Foundry; run with `pytest -m slow` ----------


@pytest.fixture
def live_llm() -> LlmAdapter:
    """The real adapter from .env settings (LLM_PROVIDER, Foundry endpoint and key)."""
    return build_llm_adapter(get_settings())


@pytest.mark.slow
def test_risk_scoring_agent_live_mi003_flags_overstated_income(
    live_llm: LlmAdapter,
) -> None:
    """Claude reads MI-003's open items: income_overstated citing D1, and the tier is high."""
    risk = risk_scoring_agent(
        build_mi003_applicant(), build_mi003_enrichment(), live_llm
    ).output

    income_citations = []
    for signal in risk.signals:
        if signal.signal_type == "income_overstated":
            income_citations.extend(signal.cited_item_ids)
    assert {
        "income_overstated_cites_d1": "D1" in income_citations,
        "tier": risk.scorecard.tier,
    } == {"income_overstated_cites_d1": True, "tier": "high"}
