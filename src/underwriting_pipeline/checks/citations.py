"""Checks that every risk signal rests on open items that exist, so none is made up."""

from underwriting_pipeline.models.risk import RiskSignalFinding


def find_citation_problems(
    signals: list[RiskSignalFinding], known_item_ids: set[str]
) -> list[str]:
    """List every signal that cites no items, and every cited ID that isn't a known item.

    A repeated signal type isn't a problem: the scorecard counts each type once.

    Args:
        signals: the signals Claude picked.
        known_item_ids: the case's open item IDs, e.g. {"F1", "F2", "D1", "N1"}.

    Returns:
        One line per problem, in signal order, e.g. ["income_overstated cites unknown
        item D9"]; empty if every citation is valid.
    """
    problems = []
    for signal in signals:
        if not signal.cited_item_ids:
            problems.append(f"{signal.signal_type} cites no items")
        for item_id in signal.cited_item_ids:
            if item_id not in known_item_ids:
                problems.append(f"{signal.signal_type} cites unknown item {item_id}")
    return problems
