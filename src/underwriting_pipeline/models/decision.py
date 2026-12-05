"""The case's outcome: what Claude recommends, and the decision the lender receives.

RecommendationFindings is what the LLM returns; Decision adds what code sets: the premium
tier on approvals, and who decided (Claude, or code overriding or escalating).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

Outcome = Literal["approve", "decline", "refer"]
PremiumTier = Literal["standard", "elevated", "high"]
# "llm": Claude's recommendation stands; "code_override": decision_check turned an
# approve into refer; "code_escalation": an agent failed and code referred the case.
DecidedBy = Literal["llm", "code_override", "code_escalation"]


class RecommendationFindings(BaseModel):
    """What Claude returns: the outcome and its reasons; no premium tier, code sets that.

    Attributes:
        outcome: "approve", "decline" or "refer".
        reasons: specific one-line reasons, citing item IDs or factors, e.g.
            "D1: stated income 120,000 vs verified 92,000".
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    outcome: Outcome
    reasons: list[str]


class Decision(BaseModel):
    """The outcome the lender receives, with its reasons, premium tier and who decided.

    Attributes:
        outcome: "approve", "decline" or "refer".
        reasons: specific one-line reasons for the outcome.
        premium_tier: set from the risk tier on approvals; None otherwise.
        decided_by: "llm", "code_override" or "code_escalation".
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    outcome: Outcome
    reasons: list[str]
    premium_tier: PremiumTier | None
    decided_by: DecidedBy
