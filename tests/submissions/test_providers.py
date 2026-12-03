from collections.abc import Iterator
from pathlib import Path

import pytest

from underwriting_pipeline.submissions import providers

PROVIDER_GETTERS = [
    providers.get_submission_repository,
    providers.get_submission_service,
]


@pytest.fixture(autouse=True)
def fresh_provider_caches(project_folder: Path) -> Iterator[None]:
    """Every test here runs in the empty project_folder, with the submissions getters' caches cleared.

    Cleared before and after, so no instance built over the real data/ or by another test leaks in.
    """
    for provider_getter in PROVIDER_GETTERS:
        provider_getter.cache_clear()
    yield
    for provider_getter in PROVIDER_GETTERS:
        provider_getter.cache_clear()


def test_get_submission_service_called_twice_returns_same_instance() -> None:
    """get_submission_service() is cached, so two calls return the very same service object."""
    first_service = providers.get_submission_service()

    second_service = providers.get_submission_service()

    assert first_service is second_service
