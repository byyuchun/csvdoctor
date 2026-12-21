"""Deterministic CSV cleaning operations."""

from __future__ import annotations

from typing import Any

from csvdoctor.io import Table


def normalize_empty_values(table: Table, aliases: list[str], replacement: str = "") -> Table:
    """Replace exact missing-value aliases in all columns."""

    alias_set = set(aliases)
    rows = [
        [replacement if value in alias_set else value for value in row]
        for row in table.rows
    ]
    return Table(table.columns.copy(), rows, table.source, table.delimiter, table.encoding)


def trim_values(table: Table, columns: list[str] | None = None) -> Table:
    """Strip surrounding whitespace from all cells or selected columns."""

    indices = (
        list(range(len(table.columns)))
        if columns is None
        else [table.column_index(name) for name in columns]
    )
    index_set = set(indices)
    rows = [
        [value.strip() if index in index_set else value for index, value in enumerate(row)]
        for row in table.rows
    ]
    return Table(table.columns.copy(), rows, table.source, table.delimiter, table.encoding)


def deduplicate(table: Table, columns: list[str] | None = None) -> tuple[Table, int]:
    """Keep the first occurrence of each full row or unique column tuple."""

    indices = (
        list(range(len(table.columns)))
        if columns is None
        else [table.column_index(name) for name in columns]
    )
    seen: set[tuple[str, ...]] = set()
    rows = []
    for row in table.rows:
        identity = tuple(row[index] for index in indices)
        if identity in seen:
            continue
        seen.add(identity)
        rows.append(row.copy())
    result = Table(
        table.columns.copy(), rows, table.source, table.delimiter, table.encoding
    )
    return result, len(table.rows) - len(rows)


def clean_table(
    table: Table,
    *,
    trim: bool = False,
    trim_columns: list[str] | None = None,
    empty_aliases: list[str] | None = None,
    deduplicate_columns: list[str] | None = None,
) -> tuple[Table, dict[str, Any]]:
    """Apply normalization in a predictable order and summarize removals."""

    removed = 0
    if trim or trim_columns:
        table = trim_values(table, trim_columns)
    if empty_aliases:
        table = normalize_empty_values(table, empty_aliases)
    if deduplicate_columns is not None:
        table, removed = deduplicate(table, deduplicate_columns or None)
    return table, {"rows_before": len(table.rows) + removed, "rows_removed_duplicates": removed}
