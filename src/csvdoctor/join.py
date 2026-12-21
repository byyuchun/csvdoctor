"""Relational joins for in-memory CSV tables."""

from __future__ import annotations

from collections import defaultdict
from typing import Literal

from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import Table

JoinHow = Literal["inner", "left", "right", "outer"]


def join_tables(
    left: Table,
    right: Table,
    *,
    left_on: str,
    right_on: str,
    how: JoinHow = "inner",
    left_prefix: str = "",
    right_prefix: str = "",
) -> tuple[Table, dict[str, int]]:
    """Join rows while preserving left order and then unmatched right rows."""

    left_index = left.column_index(left_on)
    right_index = right.column_index(right_on)
    right_groups: dict[str, list[tuple[int, list[str]]]] = defaultdict(list)
    for right_index_in_table, row in enumerate(right.rows):
        right_groups[row[right_index]].append((right_index_in_table, row))

    left_columns = [f"{left_prefix}{name}" for name in left.columns]
    right_output_columns = [
        f"{right_prefix}{name}" for name in right.columns if name != right_on
    ]
    output_columns = left_columns + right_output_columns
    if len(set(output_columns)) != len(output_columns):
        raise ValidationConfigError(
            "join would create duplicate output columns; set --left-prefix or --right-prefix"
        )

    rows: list[list[str]] = []
    matched_right: set[int] = set()
    matched_left = 0
    right_values = [
        [value for index, value in enumerate(row) if index != right_index]
        for row in right.rows
    ]

    for left_row in left.rows:
        matches = right_groups.get(left_row[left_index], [])
        if matches:
            matched_left += 1
            for right_row_index, right_row in matches:
                matched_right.add(right_row_index)
                rows.append(left_row + right_values[right_row_index])
        elif how in {"left", "outer"}:
            rows.append(left_row + [""] * (len(right.columns) - 1))

    if how in {"right", "outer"}:
        for right_row_index, right_row in enumerate(right.rows):
            if right_row_index not in matched_right:
                rows.append([""] * len(left.columns) + right_values[right_row_index])

    table = Table(
        columns=output_columns,
        rows=rows,
        source=f"{left.source} + {right.source}",
        delimiter=left.delimiter,
        encoding=left.encoding,
    )
    summary = {
        "left_rows": len(left.rows),
        "right_rows": len(right.rows),
        "matched_left_rows": matched_left,
        "output_rows": len(rows),
    }
    return table, summary
