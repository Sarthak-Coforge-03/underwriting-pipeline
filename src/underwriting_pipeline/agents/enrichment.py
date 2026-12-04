"""enrichment_agent: compares the report with the borrower's third-party records."""

import json
from pathlib import Path

from underwriting_pipeline.checks.verified_figures import collect_verified_figures
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import ApplicantDetails
from underwriting_pipeline.models.enrichment import (
    Discrepancy,
    DiscrepancyFinding,
    Enrichment,
    EnrichmentFindings,
    NewDataFinding,
    NewDataItem,
)
from underwriting_pipeline.records.models import BorrowerRecords

STAGE = "enrichment"
PROMPT_FILE = Path(__file__).parent / "prompts" / "enrichment.md"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
JSON_INDENT = 2
# IDs later steps cite: discrepancies D1, D2…, new data N1, N2…, in reply order.
DISCREPANCY_ID_PREFIX = "D"
NEW_DATA_ID_PREFIX = "N"
FIRST_ITEM_NUMBER = 1


def enrichment_agent(
    details: ApplicantDetails,
    records: BorrowerRecords,
    llm: LlmAdapter,
) -> AgentResult[Enrichment]:
    """Copy the verified figures from the records, and list what differs from the report.

    The records are looked up before this runs (the fetch_records step), so the agent
    does no I/O of its own besides the LLM call.

    Args:
        details: the applicant fields intake extracted.
        records: the borrower's credit report, employment record and valuation.
        llm: the adapter to call, real (Foundry) or a test fake.

    Returns:
        AgentResult whose output is the Enrichment: verified figures copied by code,
        plus the LLM's checked discrepancies (numbered D1…) and new data (N1…) in reply
        order; plus the call's model and token counts.

    Raises:
        InvalidAgentOutput: if a discrepancy names a field the applicant doesn't have.
        LlmTimeout, LlmUnavailable, LlmRequestRejected: passed through from the adapter.
    """
    verified = collect_verified_figures(records)
    request = _build_request(details, records)
    llm_result = llm.generate_structured(request)
    findings = llm_result.parsed
    _raise_if_unknown_fields(findings)
    # Numbered only after the check, so a rejected reply never gets IDs.
    enrichment = Enrichment(
        verified=verified,
        discrepancies=_number_discrepancies(findings.discrepancies),
        new_data=_number_new_data(findings.new_data),
    )
    return AgentResult[Enrichment](
        output=enrichment,
        model=llm_result.model,
        input_tokens=llm_result.input_tokens,
        output_tokens=llm_result.output_tokens,
    )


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


def _number_discrepancies(
    discrepancy_findings: list[DiscrepancyFinding],
) -> list[Discrepancy]:
    """Give each discrepancy an ID by its position in the reply: D1, D2…

    Code assigns IDs so later steps can cite them, and every cited ID can be checked.

    Args:
        discrepancy_findings: the LLM's discrepancies, already checked, in reply order.

    Returns:
        The same discrepancies, in the same order, each with its item_id.
    """
    discrepancies = []
    for item_number, finding in enumerate(
        discrepancy_findings, start=FIRST_ITEM_NUMBER
    ):
        discrepancies.append(
            Discrepancy(
                item_id=f"{DISCREPANCY_ID_PREFIX}{item_number}",
                field_name=finding.field_name,
                report_value=finding.report_value,
                record_value=finding.record_value,
                severity=finding.severity,
                affects=finding.affects,
                explanation=finding.explanation,
            )
        )
    return discrepancies


def _number_new_data(new_data_findings: list[NewDataFinding]) -> list[NewDataItem]:
    """Give each new data item an ID by its position in the reply: N1, N2…

    Args:
        new_data_findings: the LLM's new data items, in reply order.

    Returns:
        The same items, in the same order, each with its item_id.
    """
    new_data_items = []
    for item_number, finding in enumerate(new_data_findings, start=FIRST_ITEM_NUMBER):
        new_data_items.append(
            NewDataItem(
                item_id=f"{NEW_DATA_ID_PREFIX}{item_number}",
                source=finding.source,
                description=finding.description,
                severity=finding.severity,
                affects=finding.affects,
            )
        )
    return new_data_items
