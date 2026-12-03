"""Cached getters returning one shared submission repository and service for the process.

Built on first use from get_settings(). Tests clear a getter's cache with
get_<name>.cache_clear().
"""

from functools import lru_cache

from underwriting_pipeline.config import get_settings
from underwriting_pipeline.submissions.repository import TextFileSubmissionRepository
from underwriting_pipeline.submissions.service import SubmissionService


@lru_cache(maxsize=1)
def get_submission_repository() -> TextFileSubmissionRepository:
    """Return the process-wide submission repository, over the configured folder.

    Returns:
        The same TextFileSubmissionRepository over settings.submissions_dir on every call.
    """
    return TextFileSubmissionRepository(get_settings().submissions_dir)


@lru_cache(maxsize=1)
def get_submission_service() -> SubmissionService:
    """Return the process-wide submission service.

    Returns:
        The same SubmissionService, over get_submission_repository(), on every call.
    """
    return SubmissionService(get_submission_repository())
