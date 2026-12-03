from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from underwriting_pipeline.config import get_settings
from underwriting_pipeline.records import providers

RECORD_FOLDERS = [
    Path("data/mock/credit_reports"),
    Path("data/mock/employment"),
    Path("data/mock/valuations"),
    Path("data/submissions"),
]
CACHED_GETTERS = [
    get_settings,
    providers.get_credit_report_repository,
    providers.get_employment_repository,
    providers.get_valuation_repository,
    providers.get_credit_report_service,
    providers.get_employment_service,
    providers.get_valuation_service,
]


@pytest.fixture
def empty_project_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """An empty project folder with the default data folders, as the working directory.

    Clears every cached getter before and after, so no real data/ or earlier instance leaks in.
    """
    monkeypatch.chdir(tmp_path)
    for record_folder in RECORD_FOLDERS:
        (tmp_path / record_folder).mkdir(parents=True)
    for cached_getter in CACHED_GETTERS:
        cached_getter.cache_clear()
    yield tmp_path
    for cached_getter in CACHED_GETTERS:
        cached_getter.cache_clear()


@pytest.mark.parametrize(
    "get_service",
    [
        providers.get_credit_report_service,
        providers.get_employment_service,
        providers.get_valuation_service,
    ],
    ids=["credit_report", "employment", "valuation"],
)
def test_service_getter_called_twice_returns_same_instance(
    empty_project_folder: Path, get_service: Callable[[], object]
) -> None:
    """Each service getter is cached, so two calls return the very same service object."""
    first_service = get_service()

    second_service = get_service()

    assert first_service is second_service
