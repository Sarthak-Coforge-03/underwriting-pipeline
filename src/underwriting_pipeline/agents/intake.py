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
    IntakeFlags,
)
from underwriting_pipeline.models.evidence import Evidence

STAGE = "intake"
PROMPT_FILE = Path(__file__).parent / "prompts" / "intake.md"
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding="utf-8")


def intake_agent(report_text: str, llm: LlmAdapter) -> AgentResult[Applicant]:
    """Extract the applicant's fields from the report and verify each against it.

    Args:
        report_text: the underwriter's report, exactly as submitted.
        llm: the adapter to call, real (Foundry) or a test fake.

    Returns:
        AgentResult whose output is the Applicant: every non-null field backed by a
        verbatim quote, and flags with the missing required fields (computed here),
        conflicts and pending documents; plus the call's model and token counts.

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
    """Combine the LLM's extraction with the missing-field list code computes.

    Args:
        extraction: the checked LLM output.

    Returns:
        The Applicant with flags.missing_required_fields filled in by code.
    """
    flags = IntakeFlags(
        missing_required_fields=find_missing_required_fields(extraction.details),
        conflicts=extraction.conflicts,
        pending_documents=extraction.pending_documents,
    )
    return Applicant(details=extraction.details, flags=flags)
