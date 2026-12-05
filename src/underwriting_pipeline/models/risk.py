"""What risk scoring works with: the numbers and zones code computes, and the scorecard."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from underwriting_pipeline.rules.zones import Zone

# The only signals Claude may pick; each has fixed points in rules/scorecard.py.
RiskSignalType = Literal[
    "income_overstated",
    "undisclosed_public_record",
    "undisclosed_debt",
    "tenure_misstated",
    "recent_job_change",
    "possible_new_debt",
    "late_payments",
    "credit_score_mismatch",
    "pending_document",
]
RiskTier = Literal["low", "moderate", "high"]


class RiskMetrics(BaseModel):
    """The four factor values the lab-rule zones are placed from, all computed by code.

    Attributes:
        credit_score: the bureau's verified score.
        dti_percent: (housing payment + verified monthly debts) ÷ verified monthly
            income, as a percent rounded to 1 decimal place, e.g. 47.0.
        ltv_percent: loan ÷ the lower of price and estimated value, as a percent
            rounded to 1 decimal place, e.g. 94.0.
        years_since_bankruptcy: whole years since the most recent bankruptcy or
            foreclosure; None if there is none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_score: int
    dti_percent: float
    ltv_percent: float
    years_since_bankruptcy: int | None


class RiskZones(BaseModel):
    """The lab-rule zone each factor falls in, placed by code from RiskMetrics.

    Attributes:
        credit_score: zone of the bureau's score.
        dti: zone of the debt-to-income percent.
        ltv: zone of the loan-to-value percent.
        bankruptcy: zone of the years since the last bankruptcy or foreclosure.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    credit_score: Zone
    dti: Zone
    ltv: Zone
    bankruptcy: Zone


class RiskSignalFinding(BaseModel):
    """One risk signal as Claude picks it: a listed type, the open items it rests on, and why.

    Attributes:
        signal_type: one of the listed signals, e.g. "income_overstated".
        cited_item_ids: IDs of the flags, discrepancies or new data it rests on, e.g. ["D1"].
        reason: one line on why the cited items mean this signal.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    signal_type: RiskSignalType
    cited_item_ids: list[str]
    reason: str


class RiskSignalFindings(BaseModel):
    """What Claude returns for risk scoring: signals only, no numbers.

    Attributes:
        signals: the signals the open items point to; empty if none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    signals: list[RiskSignalFinding]


class RiskScorecard(BaseModel):
    """The score and tier, with the points kept apart so a reader sees where they came from.

    Attributes:
        zone_points: the four zones' points added up, before the cap.
        signal_points: each distinct signal's points added up, before the cap.
        score: zone_points + signal_points, capped at 100.
        tier: "low", "moderate" or "high", from the score.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    zone_points: int
    signal_points: int
    score: int
    tier: RiskTier


class Risk(BaseModel):
    """risk_scoring_agent's result: code's numbers, Claude's cited signals, and code's score.

    Attributes:
        metrics: the four factor values, computed by code.
        zones: each factor's lab-rule zone, placed by code.
        signals: Claude's signals, each citing open items that exist.
        scorecard: the points, score and tier, added up by code.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    metrics: RiskMetrics
    zones: RiskZones
    signals: list[RiskSignalFinding]
    scorecard: RiskScorecard
