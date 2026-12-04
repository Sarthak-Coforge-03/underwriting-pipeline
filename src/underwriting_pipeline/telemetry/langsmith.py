"""LangSmith tracing of graph runs, switched on from Settings rather than environment variables.

LangGraph sends each run to LangSmith by itself whenever tracing is enabled; this module
only decides whether it's enabled, where runs go, and how each run is labelled.
"""

from contextlib import AbstractContextManager

from langchain_core.runnables import RunnableConfig
from langsmith import Client, tracing_context

from underwriting_pipeline.config import Settings


def langsmith_tracing(settings: Settings) -> AbstractContextManager[None]:
    """A block inside which graph runs are traced to LangSmith exactly as settings say.

    Off is explicit, so a stray LANGSMITH_TRACING environment variable (e.g. in CI)
    can't turn tracing on behind the settings' back.

    Args:
        settings: langsmith_tracing, langsmith_api_key and langsmith_project are read.

    Returns:
        A context manager; use as `with langsmith_tracing(settings): run_case(...)`.
    """
    if not settings.langsmith_tracing:
        return tracing_context(enabled=False)
    # Settings guarantee a key whenever tracing is on.
    client = Client(api_key=settings.langsmith_api_key.get_secret_value())
    return tracing_context(
        enabled=True, project_name=settings.langsmith_project, client=client
    )


def build_run_config(case_id: str) -> RunnableConfig:
    """Label a case's graph run so it can be found in LangSmith; harmless when tracing is off.

    Args:
        case_id: the case, e.g. "MI-003".

    Returns:
        {"run_name": "case MI-003", "tags": ["MI-003"], "metadata": {"case_id": "MI-003"}}.
    """
    return {
        "run_name": f"case {case_id}",
        "tags": [case_id],
        "metadata": {"case_id": case_id},
    }
