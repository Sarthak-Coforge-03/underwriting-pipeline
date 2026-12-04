import pytest

from tests.fakes import FakeLlmAdapter
from tests.samples import build_b1003_records_service, build_mi003_details
from underwriting_pipeline.agents.enrichment import enrichment_agent
from underwriting_pipeline.config import get_settings
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.factory import build_llm_adapter
from underwriting_pipeline.llm.port import LlmAdapter
from underwriting_pipeline.models.enrichment import Discrepancy, EnrichmentFindings


def _build_income_findings(field_name: str, record_value: str) -> EnrichmentFindings:
    """An LLM reply with one income discrepancy and no new data.

    Args:
        field_name: the field the discrepancy names, real or made up.
        record_value: the income the reply claims the record shows.

    Returns:
        EnrichmentFindings with that single discrepancy.
    """
    discrepancy = Discrepancy(
        field_name=field_name,
        report_value="120,000 per year",
        record_value=record_value,
        severity="high",
        affects="dti",
        explanation="Stated income is well above the employer-confirmed salary.",
    )
    return EnrichmentFindings(discrepancies=[discrepancy], new_data=[])


# ---------- fast: FakeLlmAdapter, in-memory records, no network ----------


def test_enrichment_agent_verified_income_comes_from_record_not_llm() -> None:
    """The reply claims the record shows 999,999; verified income is still B-1003's 92,000."""
    findings = _build_income_findings("stated_annual_income", "999,999 per year")
    llm = FakeLlmAdapter(findings)

    enrichment = enrichment_agent(
        build_mi003_details(), llm, build_b1003_records_service()
    ).output

    assert enrichment.verified.annual_income == 92000


def test_enrichment_agent_unknown_field_name_raises_invalid_agent_output() -> None:
    """A discrepancy naming "salary", which isn't an applicant field, fails the attempt."""
    findings = _build_income_findings("salary", "92,000 per year")
    llm = FakeLlmAdapter(findings)

    with pytest.raises(InvalidAgentOutput):
        enrichment_agent(build_mi003_details(), llm, build_b1003_records_service())


# ---------- live: calls Claude on Foundry; run with `pytest -m slow` ----------


@pytest.fixture
def live_llm() -> LlmAdapter:
    """The real adapter from .env settings (LLM_PROVIDER, Foundry endpoint and key)."""
    return build_llm_adapter(get_settings())


@pytest.mark.slow
def test_enrichment_agent_live_mi003_finds_income_gap_and_inquiries(
    live_llm: LlmAdapter,
) -> None:
    """Claude compares MI-003 with B-1003's records: income 120k vs 92k, and the unmentioned inquiries."""
    enrichment = enrichment_agent(
        build_mi003_details(), live_llm, build_b1003_records_service()
    ).output

    discrepancy_fields = [item.field_name for item in enrichment.discrepancies]
    new_data_sources = [item.source for item in enrichment.new_data]
    assert {
        "income_discrepancy_listed": "stated_annual_income" in discrepancy_fields,
        "has_credit_report_new_data": "credit_report" in new_data_sources,
    } == {
        "income_discrepancy_listed": True,
        "has_credit_report_new_data": True,
    }
