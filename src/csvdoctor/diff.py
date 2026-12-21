"""Compare two CSV snapshots by key or by complete row content."""

from __future__ import annotations

from collections import Counter
from typing import Any

from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import Table


def _keyed_rows(table: Table, key: str) -> dict[str, dict[str, str]]:
    index = table.column_index(key)
    result: dict[str, dict[str, str]] = {}
    for row_number, row in enumerate(table.rows, start=2):
        value = row[index]
        if value == "":
            raise ValidationConfigError(f"{table.source}:{row_number}: key {key!r} is empty")
        if value in result:
            raise ValidationConfigError(f"{table.source}:{row_number}: duplicate key {value!r}")
        result[value] = dict(zip(table.columns, row, strict=True))
    return result


def diff_tables(old: Table, new: Table, *, key: str | None = None) -> dict[str, Any]:
    """Return deterministic differences between two tables."""

    old_columns = set(old.columns)
    new_columns = set(new.columns)
    result: dict[str, Any] = {
        "old_source": old.source,
        "new_source": new.source,
        "key": key,
        "columns_added": [name for name in new.columns if name not in old_columns],
        "columns_removed": [name for name in old.columns if name not in new_columns],
        "rows_added": 0,
        "rows_removed": 0,
        "rows_changed": 0,
        "changes": [],
    }

    if key is None:
        old_counts = Counter(tuple(row) for row in old.rows)
        new_counts = Counter(tuple(row) for row in new.rows)
        result["rows_removed"] = sum((old_counts - new_counts).values())
        result["rows_added"] = sum((new_counts - old_counts).values())
        result["changed"] = result["rows_added"] + result["rows_removed"] > 0
        return result

    old_rows = _keyed_rows(old, key)
    new_rows = _keyed_rows(new, key)
    shared_columns = [name for name in old.columns if name in new_columns and name != key]
    changes: list[dict[str, Any]] = []

    for key_value in sorted(old_rows.keys() | new_rows.keys()):
        before = old_rows.get(key_value)
        after = new_rows.get(key_value)
        if before is None:
            result["rows_added"] += 1
            changes.append({"kind": "added", "key": key_value, "row": after})
        elif after is None:
            result["rows_removed"] += 1
            changes.append({"kind": "removed", "key": key_value, "row": before})
        else:
            fields = {
                name: {"old": before[name], "new": after[name]}
                for name in shared_columns
                if before[name] != after[name]
            }
            if fields:
                result["rows_changed"] += 1
                changes.append({"kind": "changed", "key": key_value, "fields": fields})

    result["changes"] = changes
    result["changed"] = bool(
        changes or result["columns_added"] or result["columns_removed"]
    )
    return result
