"""Plain-text table helpers shared by the trace table and the run summary."""

COLUMN_SEPARATOR = "  "
RULE_CHARACTER = "-"
COST_DISPLAY_DECIMAL_PLACES = 4
TOTAL_LABEL = "TOTAL"


def format_row(cells: list[str], column_width_by_header: dict[str, int]) -> str:
    """Pad each cell to its column's width and join them into one line.

    Args:
        cells: one string per column, in column_width_by_header order.
        column_width_by_header: the table's columns in display order, header → width.

    Returns:
        The line, without trailing spaces.
    """
    column_widths = list(column_width_by_header.values())
    padded_cells = []
    for cell, column_width in zip(cells, column_widths, strict=True):
        padded_cells.append(cell.ljust(column_width))
    return COLUMN_SEPARATOR.join(padded_cells).rstrip()


def format_table(
    column_width_by_header: dict[str, int],
    rows: list[list[str]],
    footer_rows: list[list[str]],
) -> str:
    """Lay out a header, a rule, the rows, a rule and the footer rows.

    Args:
        column_width_by_header: the table's columns in display order, header → width.
        rows: one list of cells per row, in column order.
        footer_rows: the rows after the closing rule, e.g. [TOTAL cells, AVERAGE cells].

    Returns:
        The table as one string, one line per row.
    """
    headers = list(column_width_by_header.keys())
    header_line = format_row(headers, column_width_by_header)
    rule = RULE_CHARACTER * len(header_line)
    lines = [header_line, rule]
    for row in rows:
        lines.append(format_row(row, column_width_by_header))
    lines.append(rule)
    for footer_row in footer_rows:
        lines.append(format_row(footer_row, column_width_by_header))
    return "\n".join(lines)


def format_cost(cost_usd: float) -> str:
    """Show a cost in dollars to COST_DISPLAY_DECIMAL_PLACES, e.g. 0.0456.

    Args:
        cost_usd: the cost in US dollars.

    Returns:
        The cost as a fixed-point string, without a currency sign.
    """
    return f"{cost_usd:.{COST_DISPLAY_DECIMAL_PLACES}f}"
