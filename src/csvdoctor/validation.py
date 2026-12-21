"""Rule evaluation and stable validation reports."""

from __future__ import annotations

import re
from typing import Any

from csvdoctor.io import Table
from csvdoctor.rules import Rule
from csvdoctor.types import numeric_value, value_kind


def _matches_type(value: str, expected: str) -> bool:
    actual = value_kind(value)
    if expected == "number":
        return actual in {"integer", "number"}
    return actual == expected


def validate_table(
    table: Table,
    rules: list[Rule],
    *,
    max_violations: int = 100,
    min_rows: int = 0,
) -> dict[str, Any]:
    """Evaluate every rule and return row-oriented violations.

    CSV line numbers include the header, so the first data row is line 2.
    Empty values are skipped by all rules except ``required``.
    """

    if max_violations < 0:
        raise ValueError("max_violations must not be negative")
    if min_rows < 0:
        raise ValueError("min_rows must not be negative")

    violations: list[dict[str, Any]] = []
    total = 0

    def reject(row_number: int, column: str, rule: Rule, message: str) -> None:
        nonlocal total
        total += 1
        if len(violations) < max_violations:
            violations.append(
                {
                    "row": row_number,
                    "column": column,
                    "rule": str(rule),
                    "message": message,
                }
            )

    if len(table.rows) < min_rows:
        reject(
            1,
            "$table",
            Rule("$table", "min_rows", str(min_rows)),
            f"expected at least {min_rows} data row(s), found {len(table.rows)}",
        )

    for rule in rules:
        index = table.column_index(rule.column)
        seen: set[str] = set()
        pattern = re.compile(rule.argument) if rule.kind == "regex" and rule.argument else None
        allowed = (
            set(rule.argument.split(",")) if rule.kind == "allowed" and rule.argument else set()
        )

        for row_offset, row in enumerate(table.rows):
            value = row[index]
            row_number = row_offset + 2
            if rule.kind == "required":
                if value == "":
                    reject(row_number, rule.column, rule, "value is required")
                continue
            if value == "":
                continue

            if rule.kind == "unique":
                if value in seen:
                    reject(row_number, rule.column, rule, f"duplicate value {value!r}")
                seen.add(value)
            elif rule.kind == "min_length" and len(value) < int(rule.argument):
                reject(
                    row_number,
                    rule.column,
                    rule,
                    f"length {len(value)} is below minimum {rule.argument}",
                )
            elif rule.kind == "max_length" and len(value) > int(rule.argument):
                reject(
                    row_number,
                    rule.column,
                    rule,
                    f"length {len(value)} exceeds maximum {rule.argument}",
                )
            elif rule.kind in {"min", "max"}:
                number = numeric_value(value)
                bound = float(rule.argument)
                if number is None:
                    reject(row_number, rule.column, rule, "value must be numeric")
                elif rule.kind == "min" and number < bound:
                    reject(row_number, rule.column, rule, f"value is below minimum {bound:g}")
                elif rule.kind == "max" and number > bound:
                    reject(row_number, rule.column, rule, f"value exceeds maximum {bound:g}")
            elif pattern is not None and pattern.search(value) is None:
                reject(row_number, rule.column, rule, "value does not match the required pattern")
            elif rule.kind == "allowed" and value not in allowed:
                reject(
                    row_number,
                    rule.column,
                    rule,
                    f"value must be one of {', '.join(sorted(allowed))}",
                )
            elif rule.kind == "type" and not _matches_type(value, rule.argument):
                reject(
                    row_number,
                    rule.column,
                    rule,
                    f"expected {rule.argument}, found {value_kind(value)}",
                )

    return {
        "source": table.source,
        "valid": total == 0,
        "rows_checked": len(table.rows),
        "rules_checked": len(rules) + (1 if min_rows else 0),
        "minimum_rows": min_rows,
        "violation_count": total,
        "violations": violations,
        "truncated": total > len(violations),
    }
