import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from underwriting_pipeline.data_access.errors import InvalidRecordId, RecordNotFound
from underwriting_pipeline.data_access.repositories.base import Repository
from underwriting_pipeline.data_access.repositories.in_memory import (
    InMemoryRepository,
)
from underwriting_pipeline.data_access.repositories.json_file import (
    JsonFileRepository,
)
from underwriting_pipeline.records.models import CreditReport

CREDIT_REPORT_B1003 = {
    "borrower_id": "B-1003",
    "report_date": "2026-11-15",
    "credit_score": 684,
    "accounts": [
        {
            "creditor": "Federal Student Aid Servicer",
            "account_type": "student_loan",
            "balance": 38400,
            "monthly_payment": 650,
            "status": "current",
        }
    ],
    "hard_inquiries": [
        {"creditor": "Lakeside Auto Credit", "inquiry_date": "2026-10-08"}
    ],
    "public_records": [],
}


def _write_json_record(folder: Path, record_id: str, record: dict) -> None:
    """Write one record as <folder>/<record_id>.json, the layout JsonFileRepository reads.

    Args:
        folder: existing folder to write into.
        record_id: file name without the .json extension.
        record: the record's fields, as they appear in the JSON file.
    """
    record_file = folder / f"{record_id}.json"
    record_file.write_text(json.dumps(record))


def _build_json_file_repository(tmp_path: Path) -> Repository[CreditReport]:
    """Build a JsonFileRepository over a tmp folder holding B-1003's credit report.

    Args:
        tmp_path: pytest's per-test temporary folder.

    Returns:
        A repository whose only record is B-1003.
    """
    _write_json_record(tmp_path, "B-1003", CREDIT_REPORT_B1003)
    return JsonFileRepository(CreditReport, tmp_path)


def _build_in_memory_repository(tmp_path: Path) -> Repository[CreditReport]:
    """Build an InMemoryRepository holding B-1003's credit report.

    Args:
        tmp_path: unused; keeps the same signature as the JSON builder.

    Returns:
        A repository whose only record is B-1003.
    """
    credit_report = CreditReport.model_validate(CREDIT_REPORT_B1003)
    return InMemoryRepository(CreditReport, {"B-1003": credit_report})


@pytest.fixture(
    params=[_build_json_file_repository, _build_in_memory_repository],
    ids=["json_file", "in_memory"],
)
def credit_report_repository(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Repository[CreditReport]:
    """Every Repository implementation, each holding only B-1003's credit report.

    Contract tests using it run once per implementation, so all storage behaves alike.
    """
    build_repository = request.param
    return build_repository(tmp_path)


# ---------- Repository contract (every implementation) ----------


def test_repository_get_known_id_returns_its_record(
    credit_report_repository: Repository[CreditReport],
) -> None:
    """get("B-1003") returns B-1003's credit report, with credit score 684."""
    credit_report = credit_report_repository.get("B-1003")

    assert credit_report.credit_score == 684


def test_repository_get_unknown_id_raises_record_not_found(
    credit_report_repository: Repository[CreditReport],
) -> None:
    """get("B-9999") for a borrower with no record raises RecordNotFound."""
    with pytest.raises(RecordNotFound):
        credit_report_repository.get("B-9999")


def test_repository_get_id_with_path_separators_raises_invalid_record_id(
    credit_report_repository: Repository[CreditReport],
) -> None:
    """get("../secrets") is refused before any lookup, so IDs can't escape the folder."""
    with pytest.raises(InvalidRecordId):
        credit_report_repository.get("../secrets")


# ---------- JsonFileRepository ----------


def test_json_file_repository_record_with_unknown_field_raises_validation_error(
    tmp_path: Path,
) -> None:
    """A file with a field the model doesn't know (a typo) fails instead of being ignored."""
    record_with_typo = dict(CREDIT_REPORT_B1003)
    record_with_typo["credit_scor"] = 700
    _write_json_record(tmp_path, "B-1003", record_with_typo)
    repository = JsonFileRepository(CreditReport, tmp_path)

    with pytest.raises(ValidationError):
        repository.get("B-1003")
