"""Simulated LLM failures for demos: FAULT=risk_scoring:timeout.

While FAULT is set, every LLM call from that stage fails, in every case. FaultInjectingAdapter
wraps the real adapter behind the same LlmAdapter port, so the pipeline's retry and
escalation code handles a simulated failure exactly like a real one.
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
ERROR_TYPE_BY_FAULT_KIND: dict[str, type[LlmError]] = {
    "timeout": LlmTimeout,
    "unavailable": LlmUnavailable,
    "rejected": LlmRequestRejected,
}
PART_SEPARATOR = ":"
# stage, fault kind
SPEC_PART_COUNT = 2


class FaultSpec(BaseModel):
    """Which stage fails and how; it fails on every call, in every case.

    Attributes:
        stage: the agent stage whose LLM calls fail, e.g. "risk_scoring".
        fault_kind: the simulated error: timeout, unavailable or rejected.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    stage: FaultStage
    fault_kind: FaultKind


def parse_fault_spec(fault_text: str) -> FaultSpec:
    """Read a FAULT value of the form stage:kind.

    Args:
        fault_text: e.g. "risk_scoring:timeout".

    Returns:
        The FaultSpec it describes.

    Raises:
        ValueError: if it doesn't have exactly two parts, or a part isn't an allowed value.
    """
    spec_parts = fault_text.split(PART_SEPARATOR)
    if len(spec_parts) != SPEC_PART_COUNT:
        raise ValueError(
            f"FAULT {fault_text!r} must look like stage:kind, e.g. risk_scoring:timeout"
        )
    try:
        return FaultSpec(stage=spec_parts[0], fault_kind=spec_parts[1])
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
