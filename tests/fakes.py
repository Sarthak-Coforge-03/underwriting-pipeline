"""Test doubles shared across test modules."""

from pydantic import BaseModel

from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest, LlmResult

FAKE_MODEL_ID = "fake-model"


class FakeLlmAdapter(LlmAdapter):
    """An LlmAdapter that returns a canned reply and records every request; no network.

    Attributes:
        parsed_output: the reply every call returns, e.g. a hand-built Applicant.
        input_tokens: token count reported on every result.
        output_tokens: token count reported on every result.
        received_requests: each LlmRequest passed in, in call order.
    """

    def __init__(
        self,
        parsed_output: BaseModel,
        input_tokens: int = 0,
        output_tokens: int = 0,
    ) -> None:
        """Set the canned reply.

        Args:
            parsed_output: what every call returns as LlmResult.parsed.
            input_tokens: input token count to report; default 0.
            output_tokens: output token count to report; default 0.
        """
        self.parsed_output = parsed_output
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.received_requests: list[LlmRequest] = []

    def generate_structured[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> LlmResult[OutputT]:
        """Record the request and return the canned reply.

        Args:
            request: the request an agent sent.

        Returns:
            An LlmResult with parsed_output, model FAKE_MODEL_ID and the configured token counts.
        """
        self.received_requests.append(request)
        return LlmResult[OutputT](
            parsed=self.parsed_output,
            model=FAKE_MODEL_ID,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
        )
