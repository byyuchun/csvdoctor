"""Column-level data profiles."""

from __future__ import annotations

import statistics
from typing import Any

from csvdoctor.io import Table
from csvdoctor.types import infer_type, numeric_value


def profile_column(name: str, values: list[str]) -> dict[str, Any]:
    """Compute an exact small-table profile for one column."""

    non_empty = [value for value in values if value != ""]
    inferred = infer_type(values)
    profile: dict[str, Any] = {
        "name": name,
        "type": inferred,
        "non_empty": len(non_empty),
        "empty": len(values) - len(non_empty),
        "unique": len(set(non_empty)),
    }
    if not non_empty:
        return profile

    profile["min"] = min(non_empty)
    profile["max"] = max(non_empty)
    if inferred in {"integer", "number"}:
        numbers = [number for value in non_empty if (number := numeric_value(value)) is not None]
        if len(numbers) == len(non_empty):
            profile["min"] = min(numbers)
            profile["max"] = max(numbers)
            profile["mean"] = statistics.fmean(numbers)
            profile["median"] = statistics.median(numbers)
    elif inferred == "string":
        profile["min_length"] = min(map(len, non_empty))
        profile["max_length"] = max(map(len, non_empty))
    return profile


def profile_table(table: Table) -> dict[str, Any]:
    """Profile every column while preserving source order."""

    return {
        "source": table.source,
        "rows": len(table.rows),
        "columns": [
            profile_column(name, [row[index] for row in table.rows])
            for index, name in enumerate(table.columns)
        ],
    }
