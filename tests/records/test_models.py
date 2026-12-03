import pytest
from pydantic import ValidationError

from underwriting_pipeline.records.models import PropertyValuation

VALUATION_B1001 = {
    "borrower_id": "B-1001",
    "property_address": "27 Willow Court, Springfield",
    "estimated_value": 405000,
    "confidence": "high",
    "valuation_method": "automated_valuation_model",
    "valuation_date": "2026-11-09",
}


def test_record_assigning_a_field_raises_validation_error() -> None:
    """Records are frozen: changing estimated_value on a loaded valuation is refused."""
    valuation = PropertyValuation.model_validate(VALUATION_B1001)

    with pytest.raises(ValidationError):
        valuation.estimated_value = 1
