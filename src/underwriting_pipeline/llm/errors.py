"""Provider-neutral LLM errors; adapters translate their vendor's exceptions into these.

Each error says whether a retry could help, so retry logic (guarded() in M5) never
needs to know which provider raised it.
"""

from typing import ClassVar


class LlmError(Exception):
    """Base for every LLM failure in a pipeline stage.

    Attributes:
        stage: the pipeline stage that failed, e.g. "risk_scoring".
        reason: what went wrong, e.g. "timed out after 60s".
        is_retryable: whether another attempt could succeed; set per subclass.
    """

    is_retryable: ClassVar[bool] = False

    def __init__(self, stage: str, reason: str) -> None:
        """Build the error and its message.

        Args:
            stage: the pipeline stage that failed.
            reason: what went wrong.
        """
        super().__init__(f"{stage}: {reason}")
        self.stage = stage
        self.reason = reason


class LlmTimeout(LlmError):
    """The call took longer than the adapter's timeout. Retryable."""

    is_retryable: ClassVar[bool] = True


class LlmUnavailable(LlmError):
    """The provider couldn't serve the call right now: connection error, rate limit, 5xx. Retryable."""

    is_retryable: ClassVar[bool] = True


class LlmRequestRejected(LlmError):
    """The provider rejected the request itself (bad request, auth). Not retryable: it would fail the same way."""

    is_retryable: ClassVar[bool] = False


class InvalidAgentOutput(LlmError):
    """The reply can't be used: refused, cut off, unparseable, or failed a code check. Retryable."""

    is_retryable: ClassVar[bool] = True
