import pytest

from tests.fakes import FakeLlmAdapter
from tests.samples import (
    REPORT_TEXT_MI003,
    build_mi003_details,
    build_mi003_extraction,
)
from underwriting_pipeline.agents.intake import intake_agent
from underwriting_pipeline.config import DEFAULT_SUBMISSIONS_DIR, get_settings
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.factory import build_llm_adapter
from underwriting_pipeline.llm.port import LlmAdapter
from underwriting_pipeline.models.evidence import NumberEvidence
from underwriting_pipeline.submissions.repository import TextFileSubmissionRepository

# ---------- fast: FakeLlmAdapter, no network ----------


def test_intake_agent_missing_fields_computed_by_code_lists_required_only() -> None:
    """Null credit score and loan term (optional) and property type (required) flag only property_type."""
    details = build_mi003_details().model_copy(
        update={"stated_credit_score": None, "loan_term": None, "property_type": None}
    )
    llm = FakeLlmAdapter(build_mi003_extraction(details))

    applicant = intake_agent(REPORT_TEXT_MI003, llm).output

    missing_field_names = [
        flag.description for flag in applicant.flags.missing_required_fields
    ]
    assert missing_field_names == ["property_type"]


def test_intake_agent_numbers_flags_across_categories_in_fixed_order() -> None:
    """Missing property_type, the tenure conflict and the gift letter become F1, F2, F3."""
    details = build_mi003_details().model_copy(update={"property_type": None})
    llm = FakeLlmAdapter(build_mi003_extraction(details))

    flags = intake_agent(REPORT_TEXT_MI003, llm).output.flags

    missing_field_ids = [flag.item_id for flag in flags.missing_required_fields]
    conflict_ids = [flag.item_id for flag in flags.conflicts]
    pending_document_ids = [flag.item_id for flag in flags.pending_documents]
    assert {
        "missing_required_fields": missing_field_ids,
        "conflicts": conflict_ids,
        "pending_documents": pending_document_ids,
    } == {
        "missing_required_fields": ["F1"],
        "conflicts": ["F2"],
        "pending_documents": ["F3"],
    }


def test_intake_agent_returns_the_llm_calls_model_and_tokens() -> None:
    """A call reporting 1,200 input and 900 output tokens is passed on in the AgentResult."""
    extraction = build_mi003_extraction(build_mi003_details())
    llm = FakeLlmAdapter(extraction, input_tokens=1200, output_tokens=900)

    agent_result = intake_agent(REPORT_TEXT_MI003, llm)

    assert {
        "model": agent_result.model,
        "input_tokens": agent_result.input_tokens,
        "output_tokens": agent_result.output_tokens,
    } == {"model": "claude-opus-5-5-fast", "input_tokens": 1200, "output_tokens": 900}


def test_intake_agent_unbacked_quote_raises_invalid_agent_output() -> None:
    """An income quote that isn't in the report ("$120,000 per year") fails the attempt."""
    paraphrased_income = NumberEvidence(value=120000, quote="$120,000 per year")
    details = build_mi003_details().model_copy(
        update={"stated_annual_income": paraphrased_income}
    )
    llm = FakeLlmAdapter(build_mi003_extraction(details))

    with pytest.raises(InvalidAgentOutput):
        intake_agent(REPORT_TEXT_MI003, llm)


# ---------- live: calls Claude on Foundry; run with `pytest -m slow` ----------


@pytest.fixture
def live_llm() -> LlmAdapter:
    """The real adapter from .env settings (LLM_PROVIDER, Foundry endpoint and key)."""
    return build_llm_adapter(get_settings())


@pytest.mark.slow
def test_intake_agent_live_mi003_extracts_id_income_conflict_and_pending(
    live_llm: LlmAdapter,
) -> None:
    """Claude reads MI-003: B-1003, income 120,000, the job-change conflict and the pending gift letter."""
    applicant = intake_agent(REPORT_TEXT_MI003, live_llm).output

    assert {
        "borrower_id": applicant.details.borrower_id.value,
        "stated_annual_income": applicant.details.stated_annual_income.value,
        "has_conflict": len(applicant.flags.conflicts) > 0,
        "has_pending_documents": len(applicant.flags.pending_documents) > 0,
    } == {
        "borrower_id": "B-1003",
        "stated_annual_income": 120000,
        "has_conflict": True,
        "has_pending_documents": True,
    }


@pytest.mark.slow
@pytest.mark.parametrize("case_id", ["MI-001", "MI-002", "MI-003"])
def test_intake_agent_live_real_report_passes_evidence_check(
    live_llm: LlmAdapter, case_id: str
) -> None:
    """Each real report in data/submissions/ is extracted with every value backed by its quote."""
    repository = TextFileSubmissionRepository(DEFAULT_SUBMISSIONS_DIR)
    submission = repository.get(case_id)

    applicant = intake_agent(submission.report_text, live_llm).output

    assert applicant.details.borrower_id is not None
