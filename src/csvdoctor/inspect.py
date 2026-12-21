"""Structural CSV inspection."""

from __future__ import annotations

from csvdoctor.io import Table, unique_columns


def inspect_table(table: Table) -> dict[str, object]:
    """Return a structural summary without inferring data types."""

    empty_cells = sum(value == "" for row in table.rows for value in row)
    duplicates = unique_columns(table.columns)
    return {
        "source": table.source,
        "rows": len(table.rows),
        "columns": len(table.columns),
        "empty_cells": empty_cells,
        "duplicate_columns": duplicates,
        "column_names": table.columns,
        "delimiter": table.delimiter,
        "encoding": table.encoding,
    }
