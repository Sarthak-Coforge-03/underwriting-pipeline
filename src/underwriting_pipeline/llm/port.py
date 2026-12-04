"""The provider-neutral port every LLM adapter implements, and its request and result types."""

from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict


class LlmRequest[OutputT: BaseModel](BaseModel):
    """One structured-output call: what to send, and the model the reply must parse into.

    Attributes:
        stage: the pipeline stage making the call, e.g. "intake"; used in errors and traces.
        system_prompt: the agent's instructions.
        user_content: the case data for this call, e.g. the report text.
        output_model: the Pydantic model the reply must validate against, e.g. Applicant.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    stage: str
    system_prompt: str
    user_content: str
    output_model: type[OutputT]


class LlmResult[OutputT: BaseModel](BaseModel):
    """A successful call's parsed output plus what tracing needs to record about it.

    Attributes:
        parsed: the reply, validated as the request's output_model.
        model: the model or deployment the call was made to, e.g. "claude-opus-5-5-fast";
            billing and pricing are per deployment.
        input_tokens: tokens sent, as billed.
        output_tokens: tokens generated, as billed (includes internal reasoning).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    parsed: OutputT
    model: str
    input_tokens: int
    output_tokens: int


class LlmAdapter(ABC):
    """The port agents call; one subclass per provider or test double.

    A subclass translates its vendor's failures into the errors in llm.errors, so
    callers, such as the pipeline's retry logic, never handle vendor exceptions.
    """

    @abstractmethod
    def generate_structured[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> LlmResult[OutputT]:
        """Send the request and return the reply parsed into request.output_model.

        Args:
            request: the prompts, the stage name and the output model.

        Returns:
            The parsed reply with the serving model's name and token counts.

        Raises:
            LlmTimeout, LlmUnavailable: transient failures, worth retrying.
            LlmRequestRejected: the request itself is invalid or unauthorised; not retryable.
            InvalidAgentOutput: the reply was refused, cut off, or didn't parse.
        """
