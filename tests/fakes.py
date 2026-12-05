"""Test doubles shared across test modules."""

from datetime import datetime, timedelta

from pydantic import BaseModel

from underwriting_pipeline.llm.port import LlmAdapter, LlmRequest, LlmResult

# A real, priced deployment name: every agent result now gets priced in its trace record.
FAKE_MODEL_ID = "claude-opus-5-5-fast"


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


class ScriptedLlmAdapter(LlmAdapter):
    """An LlmAdapter that replies according to the requested output model; no network.

    Lets one fake serve a whole pipeline run, where each agent asks for a different model.
    A reply can be an exception, raised on every call, to make one stage fail.

    Attributes:
        parsed_by_output_model: the reply for each output model, e.g. {IntakeExtraction: ...}
            or {RiskSignalFindings: LlmTimeout(...)}.
    """

    def __init__(
        self, parsed_by_output_model: dict[type[BaseModel], BaseModel | Exception]
    ) -> None:
        """Set the replies.

        Args:
            parsed_by_output_model: what to return as LlmResult.parsed, or raise, for each
                output model.
        """
        self.parsed_by_output_model = parsed_by_output_model

    def generate_structured[OutputT: BaseModel](
        self, request: LlmRequest[OutputT]
    ) -> LlmResult[OutputT]:
        """Return the scripted reply for the request's output model, or raise it if it's an error.

        Args:
            request: the request an agent sent.

        Returns:
            An LlmResult with the scripted reply, model FAKE_MODEL_ID and 0 tokens.

        Raises:
            KeyError: if no reply is scripted for the request's output model.
            The scripted exception, if the reply is one.
        """
        reply = self.parsed_by_output_model[request.output_model]
        if isinstance(reply, Exception):
            raise reply
        return LlmResult[OutputT](
            parsed=reply,
            model=FAKE_MODEL_ID,
            input_tokens=0,
            output_tokens=0,
        )


class TickingClock:
    """A stand-in for datetime.now(UTC) that moves forward a fixed step on every call.

    Use it when the number of clock reads doesn't matter, e.g. a whole graph run.

    Attributes:
        next_time: the time the next call returns.
        step: how far each call moves the clock.
    """

    def __init__(self, start: datetime, step: timedelta) -> None:
        """Set the first time and the step.

        Args:
            start: the first time returned.
            step: added after every call, e.g. timedelta(seconds=1).
        """
        self.next_time = start
        self.step = step

    def __call__(self) -> datetime:
        """Return the current fake time, then move it forward one step.

        Returns:
            The time before this call's step.
        """
        current_time = self.next_time
        self.next_time = current_time + self.step
        return current_time


class RecordingSleep:
    """A stand-in for time.sleep that records each wait and returns at once.

    Attributes:
        waits: the seconds asked for, in call order, e.g. [1, 2].
    """

    def __init__(self) -> None:
        """Start with no waits recorded."""
        self.waits: list[float] = []

    def __call__(self, seconds: float) -> None:
        """Record the wait without sleeping.

        Args:
            seconds: how long the caller asked to wait.
        """
        self.waits.append(seconds)
