from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from underwriting_pipeline.records import providers

PROVIDER_GETTERS = [
    providers.get_credit_report_repository,
    providers.get_employment_repository,
    providers.get_valuation_repository,
    providers.get_credit_report_service,
    providers.get_employment_service,
    providers.get_valuation_service,
]


@pytest.fixture(autouse=True)
def fresh_provider_caches(project_folder: Path) -> Iterator[None]:
    """Every test here runs in the empty project_folder, with the records getters' caches cleared.

    Cleared before and after, so no instance built over the real data/ or by another test leaks in.
    """
    for provider_getter in PROVIDER_GETTERS:
        provider_getter.cache_clear()
    yield
    for provider_getter in PROVIDER_GETTERS:
        provider_getter.cache_clear()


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
    get_service: Callable[[], object],
) -> None:
    """Each service getter is cached, so two calls return the very same service object."""
    first_service = get_service()

    second_service = get_service()

    assert first_service is second_service
