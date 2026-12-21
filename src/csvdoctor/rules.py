"""Parsing for compact validation rule specifications."""

from __future__ import annotations

import re
from dataclasses import dataclass

from csvdoctor.errors import ValidationConfigError

RULE_KINDS = {
    "required",
    "unique",
    "min_length",
    "max_length",
    "min",
    "max",
    "regex",
    "allowed",
    "type",
}
ARGUMENT_RULES = {"min_length", "max_length", "min", "max", "regex", "allowed", "type"}


@dataclass(frozen=True)
class Rule:
    column: str
    kind: str
    argument: str | None = None

    def __str__(self) -> str:
        suffix = f"={self.argument}" if self.argument is not None else ""
        return f"{self.column}:{self.kind}{suffix}"


def parse_rule(text: str) -> Rule:
    """Parse ``column:kind`` or ``column:kind=argument``."""

    column, separator, remainder = text.partition(":")
    if not separator or not column or not remainder:
        raise ValidationConfigError(
            f"invalid rule {text!r}; expected column:kind or column:kind=argument"
        )
    kind, equals, argument = remainder.partition("=")
    if kind not in RULE_KINDS:
        raise ValidationConfigError(
            f"unknown rule kind {kind!r}; choose from {', '.join(sorted(RULE_KINDS))}"
        )
    if kind in ARGUMENT_RULES and not equals:
        raise ValidationConfigError(f"rule {kind!r} requires an argument")
    if kind not in ARGUMENT_RULES and equals:
        raise ValidationConfigError(f"rule {kind!r} does not take an argument")
    if equals and not argument:
        raise ValidationConfigError(f"rule {kind!r} has an empty argument")
    if kind in {"min_length", "max_length"}:
        try:
            length = int(argument)
        except ValueError as exc:
            raise ValidationConfigError(f"{kind} requires an integer") from exc
        if length < 0:
            raise ValidationConfigError(f"{kind} must not be negative")
    if kind in {"min", "max"}:
        try:
            float(argument)
        except ValueError as exc:
            raise ValidationConfigError(f"{kind} requires a number") from exc
    if kind == "regex":
        try:
            re.compile(argument)
        except re.error as exc:
            raise ValidationConfigError(f"invalid regular expression: {exc}") from exc
    if kind == "type" and argument not in {
        "integer",
        "number",
        "boolean",
        "date",
        "datetime",
        "string",
    }:
        raise ValidationConfigError(f"unsupported type {argument!r}")
    return Rule(column=column, kind=kind, argument=argument if equals else None)


def parse_rules(texts: list[str]) -> list[Rule]:
    return [parse_rule(text) for text in texts]
