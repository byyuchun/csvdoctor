"""Validation configuration loading from JSON and TOML."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from csvdoctor.errors import ValidationConfigError
from csvdoctor.rules import Rule, parse_rule


def load_rules_file(path: str | Path) -> list[Rule]:
    """Load rules from a JSON array or a TOML ``[[rule]]`` array.

    JSON may contain either ``["id:unique", ...]`` or
    ``[{"column": "age", "kind": "min", "argument": "18"}]`` objects.
    TOML uses ``[[rule]]`` tables with the same fields.
    """

    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationConfigError(f"cannot read rules file {path}: {exc.strerror or exc}") from exc

    try:
        if source.suffix.lower() == ".toml":
            data: Any = tomllib.loads(text)
            entries = data.get("rule") if isinstance(data, dict) else None
        else:
            entries = json.loads(text)
    except (json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ValidationConfigError(f"invalid rules file {path}: {exc}") from exc

    if not isinstance(entries, list):
        raise ValidationConfigError(
            f"{path}: expected a JSON rule array or TOML [[rule]] array"
        )

    rules: list[Rule] = []
    for index, entry in enumerate(entries, start=1):
        if isinstance(entry, str):
            rules.append(parse_rule(entry))
            continue
        if not isinstance(entry, dict):
            raise ValidationConfigError(f"rule {index} must be a string or an object")
        column = entry.get("column")
        kind = entry.get("kind")
        argument = entry.get("argument")
        if not isinstance(column, str) or not isinstance(kind, str):
            raise ValidationConfigError(f"rule {index} needs string column and kind fields")
        if argument is not None and not isinstance(argument, (str, int, float)):
            raise ValidationConfigError(f"rule {index} argument must be a scalar")
        text_rule = f"{column}:{kind}"
        if argument is not None:
            text_rule += f"={argument}"
        rules.append(parse_rule(text_rule))
    if not rules:
        raise ValidationConfigError(f"{path}: at least one rule is required")
    return rules
