"""The trace record: one per agent attempt, failed or not, appended to the case as it runs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue

# "ok" for a successful attempt; otherwise the kind of failure, one per step error.
AttemptOutcome = Literal[
    "ok",
    "timeout",
    "unavailable",
    "rejected",
    "invalid_output",
    "record_not_found",
    "missing_input",
]
FIRST_ATTEMPT_NUMBER = 1


class AttemptRecord(BaseModel):
    """What one agent attempt did: input, output or error, how long it took, tokens and cost.

    Attributes:
        case_id: the case, e.g. "MI-003".
        stage: the agent, e.g. "intake".
        attempt_number: which try this was at the stage, from 1.
        outcome: "ok", or the kind of failure, e.g. "timeout".
        error: the failure's message; None when the attempt succeeded.
        started_at: when the attempt started (UTC).
        duration_ms: how long it took, in whole milliseconds.
        agent_input: what the agent was given, as JSON, e.g. {"report_text": "..."}.
        agent_output: the agent's result, as JSON; {} for a failed attempt.
        model: the model or deployment that served it; None for a failed attempt.
        input_tokens: tokens sent, as billed; 0 for a failed attempt.
        output_tokens: tokens generated, as billed; 0 for a failed attempt.
        cost_usd: what those tokens cost at the model's rates.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    stage: str
    attempt_number: int
    outcome: AttemptOutcome
    error: str | None
    started_at: datetime
    duration_ms: int
    agent_input: dict[str, JsonValue]
    agent_output: dict[str, JsonValue]
    model: str | None
    input_tokens: int
    output_tokens: int
    cost_usd: float
