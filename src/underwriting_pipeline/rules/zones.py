"""Places each risk factor in its lab-rule zone: approve, refer or decline.

Simplified lab rules, not any real insurer's guidelines. Zones come only from verified
numbers, never from the LLM, so the same case always lands in the same zones.
"""

from typing import Literal

# approve: safe for an automatic yes; refer: a human should look; decline: outside the rules.
Zone = Literal["approve", "refer", "decline"]

CREDIT_SCORE_APPROVE_MIN = 700
CREDIT_SCORE_REFER_MIN = 620
DTI_APPROVE_MAX_PERCENT = 43.0
DTI_REFER_MAX_PERCENT = 50.0
LTV_APPROVE_MAX_PERCENT = 95.0
LTV_REFER_MAX_PERCENT = 97.0
BANKRUPTCY_APPROVE_MIN_YEARS = 7
BANKRUPTCY_REFER_MIN_YEARS = 4


def place_credit_score_zone(credit_score: int) -> Zone:
    """Zone the bureau's credit score: 700 and up approve, 620 to 699 refer, lower decline.

    Args:
        credit_score: the verified score, 300 to 850.

    Returns:
        "approve", "refer" or "decline".
    """
    if credit_score >= CREDIT_SCORE_APPROVE_MIN:
        return "approve"
    if credit_score >= CREDIT_SCORE_REFER_MIN:
        return "refer"
    return "decline"


def place_dti_zone(dti_percent: float) -> Zone:
    """Zone debt-to-income: up to 43% approve, up to 50% refer, above 50% decline.

    Args:
        dti_percent: (housing payment + monthly debts) ÷ monthly income, e.g. 47.0.

    Returns:
        "approve", "refer" or "decline".
    """
    if dti_percent <= DTI_APPROVE_MAX_PERCENT:
        return "approve"
    if dti_percent <= DTI_REFER_MAX_PERCENT:
        return "refer"
    return "decline"


def place_ltv_zone(ltv_percent: float) -> Zone:
    """Zone loan-to-value: up to 95% approve, up to 97% refer, above 97% decline.

    Args:
        ltv_percent: loan ÷ the lower of price and estimated value, e.g. 94.0.

    Returns:
        "approve", "refer" or "decline".
    """
    if ltv_percent <= LTV_APPROVE_MAX_PERCENT:
        return "approve"
    if ltv_percent <= LTV_REFER_MAX_PERCENT:
        return "refer"
    return "decline"


def place_bankruptcy_zone(years_since_bankruptcy: int | None) -> Zone:
    """Zone bankruptcy recency: none or 7+ years approve, 4 to 6 refer, under 4 decline.

    Args:
        years_since_bankruptcy: whole years since the most recent bankruptcy or
            foreclosure; None if the credit report shows none.

    Returns:
        "approve", "refer" or "decline".
    """
    if years_since_bankruptcy is None:
        return "approve"
    if years_since_bankruptcy >= BANKRUPTCY_APPROVE_MIN_YEARS:
        return "approve"
    if years_since_bankruptcy >= BANKRUPTCY_REFER_MIN_YEARS:
        return "refer"
    return "decline"
