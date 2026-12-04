"""enrichment_agent: compares the report with the borrower's third-party records."""

import json
from pathlib import Path

from underwriting_pipeline.agents.errors import MissingBorrowerId
from underwriting_pipeline.checks.verified_figures import collect_verified_figures
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import ApplicantDetails
from underwriting_pipeline.models.enrichment import Enrichment, EnrichmentFindings
from underwriting_pipeline.records.models import BorrowerRecords
from underwriting_pipeline.records.services import BorrowerRecordsService

STAGE = "enrichment"
PROMPT_FILE = Path(__file__).parent / "prompts" / "enrichment.md"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
JSON_INDENT = 2


def enrichment_agent(
    details: ApplicantDetails,
    llm: LlmAdapter,
    borrower_records_service: BorrowerRecordsService,
) -> AgentResult[Enrichment]:
    """Look up the borrower's records, copy the verified figures, and list what differs.

    Args:
        details: the applicant fields intake extracted.
        llm: the adapter to call, real (Foundry) or a test fake.
        borrower_records_service: where the three records come from.

    Returns:
        AgentResult whose output is the Enrichment: verified figures copied by code,
        plus the LLM's checked discrepancies and new data; plus the call's model and
        token counts.

    Raises:
        MissingBorrowerId: if details has no borrower_id.
        RecordNotFound: if any of the borrower's records is missing.
        InvalidAgentOutput: if a discrepancy names a field the applicant doesn't have.
        LlmTimeout, LlmUnavailable, LlmRequestRejected: passed through from the adapter.
    """
    borrower_id = _get_borrower_id(details)
    records = borrower_records_service.get_borrower_records(borrower_id)
    verified = collect_verified_figures(records)
    request = _build_request(details, records)
    llm_result = llm.generate_structured(request)
    findings = llm_result.parsed
    _raise_if_unknown_fields(findings)
    enrichment = Enrichment(
        verified=verified,
        discrepancies=findings.discrepancies,
        new_data=findings.new_data,
    )
    return AgentResult[Enrichment](
        output=enrichment,
        model=llm_result.model,
        input_tokens=llm_result.input_tokens,
        output_tokens=llm_result.output_tokens,
    )


def _get_borrower_id(details: ApplicantDetails) -> str:
    """Return the borrower ID the records are filed under.

    Args:
        details: the applicant fields intake extracted.

    Returns:
        The ID, e.g. "B-1003".

    Raises:
        MissingBorrowerId: if intake found no borrower_id.
    """
    if details.borrower_id is None:
        raise MissingBorrowerId(STAGE)
    return details.borrower_id.value


def _build_request(
    details: ApplicantDetails, records: BorrowerRecords
) -> LlmRequest[EnrichmentFindings]:
    """Put the report's values and the records in tags, so the model reads them as data.

    Args:
        details: the applicant fields intake extracted.
        records: the borrower's three records.

    Returns:
        A request for EnrichmentFindings with the enrichment system prompt.
    """
    report_values = json.dumps(_collect_report_values(details), indent=JSON_INDENT)
    records_json = records.model_dump_json(indent=JSON_INDENT)
    user_content = (
        f"<report_values>\n{report_values}\n</report_values>\n\n"
        f"<records>\n{records_json}\n</records>"
    )
    return LlmRequest[EnrichmentFindings](
        stage=STAGE,
        system_prompt=SYSTEM_PROMPT,
        user_content=user_content,
        output_model=EnrichmentFindings,
    )


def _collect_report_values(details: ApplicantDetails) -> dict[str, object]:
    """Map each applicant field to its value without the quote, which enrichment doesn't need.

    Args:
        details: the applicant fields intake extracted.

    Returns:
        Field name to value, e.g. {"stated_annual_income": {"value": 120000.0}, ...};
        None for fields the report didn't state.
    """
    value_by_field: dict[str, object] = {}
    for field_name in ApplicantDetails.model_fields:
        evidence = getattr(details, field_name)
        if evidence is None:
            value_by_field[field_name] = None
        else:
            value_by_field[field_name] = evidence.model_dump(exclude={"quote"})
    return value_by_field


def _raise_if_unknown_fields(findings: EnrichmentFindings) -> None:
    """Fail the attempt if a discrepancy names a field the applicant record doesn't have.

    Args:
        findings: the LLM's reply.

    Raises:
        InvalidAgentOutput: listing every unknown field name.
    """
    unknown_field_names = []
    for discrepancy in findings.discrepancies:
        if discrepancy.field_name not in ApplicantDetails.model_fields:
            unknown_field_names.append(discrepancy.field_name)
    if unknown_field_names:
        raise InvalidAgentOutput(
            STAGE, "unknown discrepancy fields: " + ", ".join(unknown_field_names)
        )
