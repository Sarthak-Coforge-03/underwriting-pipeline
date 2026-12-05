"""When a pipeline step is retried and how long it waits; tenacity does the counting and backoff.

Nodes run their agent in tenacity's explicit loop (`for attempt in build_retrying(...)`),
so the retry stays visible in each node rather than hidden in a wrapper.
"""

from collections.abc import Callable

from tenacity import (
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from underwriting_pipeline.data_access.errors import RecordNotFound
from underwriting_pipeline.graph.errors import MissingBorrowerId
from underwriting_pipeline.llm.errors import LlmError
from underwriting_pipeline.rules.errors import MissingRiskInput

MAX_ATTEMPTS = 3
# Exponential backoff: 1s before the 2nd attempt, 2s before the 3rd.
FIRST_WAIT_SECONDS = 1
MAX_WAIT_SECONDS = 2
# Errors a step may raise that escalate the case instead of crashing the run;
# anything else is a bug and should still fail loudly.
STEP_ERRORS = (LlmError, RecordNotFound, MissingRiskInput, MissingBorrowerId)


def is_retryable(error: BaseException) -> bool:
    """Whether another attempt could succeed: only for transient LLM failures.

    Args:
        error: what the step raised.

    Returns:
        True for an LlmError marked retryable (timeout, 429/5xx, invalid output);
        False for everything else, e.g. a rejected request or a missing record.
    """
    return isinstance(error, LlmError) and error.is_retryable


def build_retrying(sleep: Callable[[float], None]) -> Retrying:
    """Build the retry loop a node runs its agent in: 3 attempts, waits of 1s then 2s.

    Args:
        sleep: how to wait, time.sleep in the CLI, a recording fake in tests.

    Returns:
        A tenacity Retrying that retries only is_retryable errors and, once it stops,
        re-raises the last real error (not tenacity's RetryError).
    """
    return Retrying(
        stop=stop_after_attempt(MAX_ATTEMPTS),
        wait=wait_exponential(multiplier=FIRST_WAIT_SECONDS, max=MAX_WAIT_SECONDS),
        retry=retry_if_exception(is_retryable),
        sleep=sleep,
        reraise=True,
    )
