"""Frequency counts and small grouped aggregations."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import Table
from csvdoctor.types import numeric_value


def frequencies(table: Table, column: str, *, limit: int | None = 20) -> dict[str, Any]:
    """Count non-empty values in descending frequency order."""

    index = table.column_index(column)
    counts = Counter(row[index] for row in table.rows if row[index] != "")
    total = sum(counts.values())
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    if limit is not None:
        ordered = ordered[:limit]
    return {
        "column": column,
        "non_empty": total,
        "unique": len(counts),
        "values": [
            {
                "value": value,
                "count": count,
                "percent": round(count * 100 / total, 2) if total else 0.0,
            }
            for value, count in ordered
        ],
    }


def group_by(
    table: Table,
    keys: list[str],
    *,
    value_column: str | None = None,
    operation: str = "count",
) -> dict[str, Any]:
    """Aggregate rows by one or more string-valued keys."""

    if operation not in {"count", "unique", "sum", "mean"}:
        raise ValidationConfigError(f"unsupported aggregation {operation!r}")
    if operation != "count" and value_column is None:
        raise ValidationConfigError(f"{operation} requires --value-column")
    if operation in {"sum", "mean"} and value_column is None:
        raise ValidationConfigError(f"{operation} requires a numeric value column")

    key_indices = [table.column_index(name) for name in keys]
    value_index = table.column_index(value_column) if value_column else None
    groups: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for row in table.rows:
        identity = tuple(row[index] for index in key_indices)
        raw_value = row[value_index] if value_index is not None else ""
        groups[identity].append(raw_value)

    result_rows = []
    for identity in sorted(groups):
        values = groups[identity]
        record: dict[str, Any] = dict(zip(keys, identity, strict=True))
        record["rows"] = len(values)
        if operation == "count":
            record["value"] = len(values)
        elif operation == "unique":
            record["value"] = len({value for value in values if value != ""})
        else:
            numbers = [numeric_value(value) for value in values if value != ""]
            if any(number is None for number in numbers):
                raise ValidationConfigError(
                    f"group {identity!r} contains a non-numeric value in {value_column!r}"
                )
            numeric = [number for number in numbers if number is not None]
            total = sum(numeric)
            record["value"] = (
                total if operation == "sum" else total / len(numeric) if numeric else None
            )
        result_rows.append(record)

    return {
        "keys": keys,
        "operation": operation,
        "value_column": value_column,
        "groups": result_rows,
    }
