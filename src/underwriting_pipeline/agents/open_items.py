"""The case's open items (flags F…, discrepancies D…, new data N…), as later agents send them.

Shared by risk scoring and recommendation, so both prompts see the same items and IDs.
"""

from underwriting_pipeline.models.applicant import IntakeFlag, IntakeFlags
from underwriting_pipeline.models.enrichment import Enrichment


def list_flags(flags: IntakeFlags) -> list[IntakeFlag]:
    """All intake flags in their numbering order: missing fields, conflicts, pending documents.

    Args:
        flags: intake's flags.

    Returns:
        One list of every flag, e.g. [F1 conflict, F2 pending gift letter] for MI-003.
    """
    return flags.missing_required_fields + flags.conflicts + flags.pending_documents


def collect_open_items(
    flags: IntakeFlags, enrichment: Enrichment
) -> dict[str, list[dict[str, object]]]:
    """Gather every open item with its ID, ready to send to Claude as JSON.

    Args:
        flags: intake's flags, F1….
        enrichment: enrichment's result; its discrepancies D1… and new data N1….

    Returns:
        {"flags": [...], "discrepancies": [...], "new_data": [...]}, each item a dict
        with its item_id.
    """
    return {
        "flags": [flag.model_dump() for flag in list_flags(flags)],
        "discrepancies": [item.model_dump() for item in enrichment.discrepancies],
        "new_data": [item.model_dump() for item in enrichment.new_data],
    }
