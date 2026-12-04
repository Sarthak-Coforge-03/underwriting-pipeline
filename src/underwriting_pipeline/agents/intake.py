"""intake_agent: turns the underwriter's free-text report into a checked Applicant."""

from pathlib import Path

from underwriting_pipeline.checks.evidence import find_evidence_problems
from underwriting_pipeline.checks.missing_fields import find_missing_required_fields
from underwriting_pipeline.llm.errors import InvalidAgentOutput
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest
from underwriting_pipeline.models.agent_result import AgentResult
from underwriting_pipeline.models.applicant import (
    Applicant,
    ApplicantDetails,
    IntakeExtraction,
    IntakeFlag,
    IntakeFlags,
)
from underwriting_pipeline.models.evidence import Evidence

STAGE = "intake"
PROMPT_FILE = Path(__file__).parent / "prompts" / "intake.md"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")
# IDs later steps cite: F1, F2… across missing fields, conflicts, pending documents.
FLAG_ID_PREFIX = "F"
FIRST_FLAG_NUMBER = 1


def intake_agent(report_text: str, llm: LlmAdapter) -> AgentResult[Applicant]:
    """Extract the applicant's fields from the report and verify each against it.

    Args:
        report_text: the underwriter's report, exactly as submitted.
        llm: the adapter to call, real (Foundry) or a test fake.

    Returns:
        AgentResult whose output is the Applicant: every non-null field backed by a
        verbatim quote, and flags with the missing required fields (computed here),
        conflicts and pending documents, numbered F1… by code; plus the call's model
        and token counts.

    Raises:
        InvalidAgentOutput: if any value isn't backed by the report, or the reply is unusable.
        LlmTimeout, LlmUnavailable, LlmRequestRejected: passed through from the adapter.
    """
    request = _build_request(report_text)
    llm_result = llm.generate_structured(request)
    extraction = llm_result.parsed
    _raise_if_unbacked(extraction.details, report_text)
    return AgentResult[Applicant](
        output=_build_applicant(extraction),
        model=llm_result.model,
        input_tokens=llm_result.input_tokens,
        output_tokens=llm_result.output_tokens,
    )


def _build_request(report_text: str) -> LlmRequest[IntakeExtraction]:
    """Wrap the report in tags, so the model reads it as data, not instructions.

    Args:
        report_text: the underwriter's report.

    Returns:
        A request for an IntakeExtraction with the intake system prompt.
    """
    return LlmRequest[IntakeExtraction](
        stage=STAGE,
        system_prompt=SYSTEM_PROMPT,
        user_content=f"<report>\n{report_text}\n</report>",
        output_model=IntakeExtraction,
    )


def _raise_if_unbacked(details: ApplicantDetails, report_text: str) -> None:
    """Fail the attempt if any extracted value isn't backed, verbatim, by the report.

    Args:
        details: the fields the LLM extracted.
        report_text: the report they must come from.

    Raises:
        InvalidAgentOutput: listing every field that failed and why.
    """
    evidence_by_field: dict[str, Evidence] = {}
    for field_name in ApplicantDetails.model_fields:
        evidence = getattr(details, field_name)
        if evidence is not None:
            evidence_by_field[field_name] = evidence
    problems = find_evidence_problems(evidence_by_field, report_text)
    if problems:
        problem_lines = [
            f"{problem.field_name}: {problem.problem}" for problem in problems
        ]
        raise InvalidAgentOutput(STAGE, "unbacked values: " + "; ".join(problem_lines))


def _build_applicant(extraction: IntakeExtraction) -> Applicant:
    """Combine the LLM's extraction with the missing fields code computes, all flags numbered.

    Args:
        extraction: the checked LLM output.

    Returns:
        The Applicant with flags.missing_required_fields filled in by code, and every
        flag numbered F1, F2… across missing fields, then conflicts, then pending documents.
    """
    missing_field_names = find_missing_required_fields(extraction.details)

    next_flag_number = FIRST_FLAG_NUMBER
    missing_field_flags = _number_flags(missing_field_names, next_flag_number)
    next_flag_number += len(missing_field_flags)
    conflict_flags = _number_flags(extraction.conflicts, next_flag_number)
    next_flag_number += len(conflict_flags)
    pending_document_flags = _number_flags(
        extraction.pending_documents, next_flag_number
    )

    flags = IntakeFlags(
        missing_required_fields=missing_field_flags,
        conflicts=conflict_flags,
        pending_documents=pending_document_flags,
    )
    return Applicant(details=extraction.details, flags=flags)


def _number_flags(descriptions: list[str], first_number: int) -> list[IntakeFlag]:
    """Turn descriptions into flags numbered from first_number: F<first_number>, F<+1>…

    Code assigns IDs so later steps can cite them, and every cited ID can be checked.

    Args:
        descriptions: the flags' text, in order, e.g. ["property_type"].
        first_number: the number the first flag gets, e.g. 1 for "F1".

    Returns:
        One IntakeFlag per description, in the same order.
    """
    flags = []
    for flag_number, description in enumerate(descriptions, start=first_number):
        item_id = f"{FLAG_ID_PREFIX}{flag_number}"
        flags.append(IntakeFlag(item_id=item_id, description=description))
    return flags
