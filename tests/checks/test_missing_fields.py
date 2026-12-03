from tests.samples import build_mi003_details
from underwriting_pipeline.checks.missing_fields import find_missing_required_fields


def test_find_missing_required_fields_null_borrower_id_lists_it() -> None:
    """MI-003 details with borrower_id null report ["borrower_id"]; nothing else is missing."""
    details = build_mi003_details().model_copy(update={"borrower_id": None})

    missing_fields = find_missing_required_fields(details)

    assert missing_fields == ["borrower_id"]
