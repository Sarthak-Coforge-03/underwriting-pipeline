"""Simulated LLM failures for demos: FAULT=risk_scoring:timeout:always@MI-003.

FaultInjectingAdapter wraps the real adapter behind the same LlmAdapter port, so the
pipeline's retry and escalation code handles a simulated failure exactly like a real one.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from underwriting_pipeline.llm.errors import (
    LlmError,
    LlmRequestRejected,
    LlmTimeout,
    LlmUnavailable,
)
from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest, LlmResult

# The stages that call the LLM; a misspelled stage would otherwise inject nothing.
FaultStage = Literal["intake", "enrichment", "risk_scoring", "recommendation"]
FaultKind = Literal["timeout", "unavailable", "rejected"]
FaultFrequency = Literal["always"]
ERROR_TYPE_BY_FAULT_KIND: dict[str, type[LlmError]] = {
    "timeout": LlmTimeout,
    "unavailable": LlmUnavailable,
    "rejected": LlmRequestRejected,
}
PART_SEPARATOR = ":"
CASE_SEPARATOR = "@"
# stage, fault kind, frequency
SPEC_PART_COUNT = 3


class FaultSpec(BaseModel):
    """Which stage fails, how, how often, and for which case.

    Attributes:
        stage: the agent stage whose LLM calls fail, e.g. "risk_scoring".
        fault_kind: the simulated error: timeout, unavailable or rejected.
        frequency: how often it fails; only "always" for now.
        case_id: the only case it applies to, e.g. "MI-003"; None for every case.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    stage: FaultStage
    fault_kind: FaultKind
    frequency: FaultFrequency
    case_id: str | None

    def targets_case(self, case_id: str) -> bool:
        """Whether this fault applies to the given case.

        Args:
            case_id: the case about to run, e.g. "MI-001".

        Returns:
            True if the fault names this case or names no case.
        """
        return self.case_id is None or self.case_id == case_id


def parse_fault_spec(fault_text: str) -> FaultSpec:
    """Read a FAULT value of the form stage:kind:frequency[@case_id].

    Args:
        fault_text: e.g. "risk_scoring:timeout:always@MI-003", or without "@MI-003"
            for every case.

    Returns:
        The FaultSpec it describes.

    Raises:
        ValueError: if it doesn't have three parts, or a part isn't an allowed value.
    """
    case_id = None
    spec_text = fault_text
    if CASE_SEPARATOR in fault_text:
        case_parts = fault_text.split(CASE_SEPARATOR, maxsplit=1)
        spec_text = case_parts[0]
        case_id = case_parts[1]
    spec_parts = spec_text.split(PART_SEPARATOR)
    if len(spec_parts) != SPEC_PART_COUNT:
        raise ValueError(
            f"FAULT {fault_text!r} must look like stage:kind:frequency[@case_id], "
            "e.g. risk_scoring:timeout:always@MI-003"
        )
    try:
        return FaultSpec(
            stage=spec_parts[0],
            fault_kind=spec_parts[1],
            frequency=spec_parts[2],
            case_id=case_id,
        )
    except ValidationError as error:
        raise ValueError(f"FAULT {fault_text!r} is invalid: {error}") from error


class FaultInjectingAdapter(LlmAdapter):
    """An LlmAdapter that fails every call from one stage and passes the rest through.

    Attributes:
        inner: the real adapter that serves the calls that aren't faulted.
        fault_spec: which stage fails and with which error.
    """

    def __init__(self, inner: LlmAdapter, fault_spec: FaultSpec) -> None:
        """Wrap the real adapter.

        Args:
            inner: the adapter to pass unfaulted calls to.
            fault_spec: the fault to inject.
        """
        self.inner = inner
        self.fault_spec = fault_spec

    def generate_structured[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> LlmResult[OutputT]:
        """Raise the simulated error for the faulted stage; otherwise call the real adapter.

        Args:
            request: the request an agent sent.

        Returns:
            The inner adapter's result, for any other stage.

        Raises:
            LlmTimeout, LlmUnavailable or LlmRequestRejected: for the faulted stage,
                with a reason that says it was simulated.
        """
        if request.stage == self.fault_spec.stage:
            error_type = ERROR_TYPE_BY_FAULT_KIND[self.fault_spec.fault_kind]
            raise error_type(
                request.stage, f"simulated {self.fault_spec.fault_kind} (FAULT)"
            )
        return self.inner.generate_structured(request)
