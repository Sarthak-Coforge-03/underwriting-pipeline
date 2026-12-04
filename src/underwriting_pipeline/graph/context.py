"""What nodes need besides the case itself, passed in through LangGraph's runtime context."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from underwriting_pipeline.llm.port import LlmAdapter
from underwriting_pipeline.records.services import BorrowerRecordsService


@dataclass(frozen=True)
class PipelineContext:
    """The run's dependencies; nodes read them as runtime.context, never from state.

    Attributes:
        llm: the adapter every agent calls, e.g. build_llm_adapter(settings) or a test fake.
        borrower_records_service: where fetch_records looks up the borrower's records.
        get_current_time: returns the current UTC time, e.g. lambda: datetime.now(UTC).
    """

    llm: LlmAdapter
    borrower_records_service: BorrowerRecordsService
    get_current_time: Callable[[], datetime]
