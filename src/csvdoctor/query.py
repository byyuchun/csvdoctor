"""Declarative row filtering and deterministic sorting."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cmp_to_key
from typing import Any

from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import Table
from csvdoctor.types import numeric_value

OPERATORS = ("!=", ">=", "<=", "=", ">", "<", "~=", "contains", "startswith")


@dataclass(frozen=True)
class Condition:
    column: str
    operator: str
    value: str

    def matches(self, actual: str) -> bool:
        if self.operator == "=":
            return actual == self.value
        if self.operator == "!=":
            return actual != self.value
        if self.operator == "contains":
            return self.value in actual
        if self.operator == "startswith":
            return actual.startswith(self.value)
        if self.operator == "~=":
            return re.search(self.value, actual) is not None

        actual_number = numeric_value(actual)
        expected_number = numeric_value(self.value)
        if actual_number is not None and expected_number is not None:
            left: Any = actual_number
            right: Any = expected_number
        else:
            left, right = actual, self.value
        if self.operator == ">":
            return left > right
        if self.operator == ">=":
            return left >= right
        if self.operator == "<":
            return left < right
        if self.operator == "<=":
            return left <= right
        raise ValidationConfigError(f"unsupported operator {self.operator!r}")


def parse_condition(text: str) -> Condition:
    """Parse ``column operator value`` without executing Python."""

    for operator in OPERATORS:
        marker = f" {operator} "
        if marker in text:
            column, value = text.split(marker, 1)
            if column and value:
                if operator == "~=":
                    try:
                        re.compile(value)
                    except re.error as exc:
                        raise ValidationConfigError(f"invalid filter regex: {exc}") from exc
                return Condition(column, operator, value)
    raise ValidationConfigError(
        f"invalid condition {text!r}; expected 'column = value' with spaces around the operator"
    )


def filter_rows(table: Table, conditions: list[Condition]) -> Table:
    indices = [table.column_index(condition.column) for condition in conditions]
    rows = []
    for row in table.rows:
        if all(
            condition.matches(row[index])
            for condition, index in zip(conditions, indices, strict=True)
        ):
            rows.append(row.copy())
    return Table(table.columns.copy(), rows, table.source, table.delimiter, table.encoding)


def sort_rows(table: Table, column: str | None, *, descending: bool = False) -> Table:
    if column is None:
        return Table(
            table.columns.copy(),
            [row.copy() for row in table.rows],
            table.source,
            table.delimiter,
            table.encoding,
        )
    index = table.column_index(column)

    def compare(left: list[str], right: list[str]) -> int:
        a, b = left[index], right[index]
        a_number, b_number = numeric_value(a), numeric_value(b)
        if a == "" and b != "":
            return 1
        if b == "" and a != "":
            return -1
        if a_number is not None and b_number is not None:
            result = (a_number > b_number) - (a_number < b_number)
        else:
            result = (a > b) - (a < b)
        return -result if descending else result

    rows = sorted(table.rows, key=cmp_to_key(compare))
    return Table(table.columns.copy(), rows, table.source, table.delimiter, table.encoding)
