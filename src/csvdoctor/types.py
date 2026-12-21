"""Deterministic type inference for untyped CSV values."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

_INTEGER = re.compile(r"^[+-]?\d+$")
_BOOLEAN_VALUES = {"true", "false"}


def value_kind(value: str) -> str:
    """Return the narrowest supported kind for one non-empty value."""

    if _INTEGER.fullmatch(value):
        return "integer"
    try:
        number = Decimal(value)
        if number.is_finite():
            return "number"
    except InvalidOperation:
        pass
    if value.lower() in _BOOLEAN_VALUES:
        return "boolean"
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        if "T" in value or " " in value:
            return "datetime"
    except ValueError:
        pass
    try:
        date.fromisoformat(value)
        return "date"
    except ValueError:
        pass
    return "string"


def infer_type(values: list[str]) -> str:
    """Infer a column type, ignoring empty cells.

    Mixed numeric integers and decimals become ``number``. Any incompatible
    values make the column ``string``; an entirely empty column is ``empty``.
    """

    kinds = {value_kind(value) for value in values if value != ""}
    if not kinds:
        return "empty"
    if kinds <= {"integer", "number"}:
        return "integer" if kinds == {"integer"} else "number"
    if len(kinds) == 1:
        return kinds.pop()
    return "string"


def numeric_value(value: str) -> float | None:
    """Convert a finite numeric value, or return ``None``."""

    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None
