"""Portable CSV schema inference and compatibility checks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import Table
from csvdoctor.types import value_kind

SCHEMA_VERSION = 1


def infer_schema(table: Table) -> dict[str, Any]:
    """Infer the dominant non-empty type for every column.

    A schema describes observed data, so empty columns use the permissive
    ``string`` type rather than failing future rows unexpectedly.
    """

    fields = []
    for index, name in enumerate(table.columns):
        kinds = {
            kind
            for row in table.rows
            if (value := row[index]) != ""
            for kind in [value_kind(value)]
        }
        if kinds <= {"integer", "number"} and kinds:
            inferred = "number" if "number" in kinds else "integer"
        elif len(kinds) == 1:
            inferred = next(iter(kinds))
        else:
            inferred = "string"
        fields.append({"name": name, "type": inferred, "required": False})
    return {"schema_version": SCHEMA_VERSION, "columns": fields}


def load_schema(path: str | Path) -> dict[str, Any]:
    """Load and structurally validate a schema document."""

    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValidationConfigError(f"cannot read schema {path}: {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValidationConfigError(f"invalid schema JSON: {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("columns"), list):
        raise ValidationConfigError("schema must be an object with a columns list")
    names: set[str] = set()
    for field in data["columns"]:
        if not isinstance(field, dict) or not isinstance(field.get("name"), str):
            raise ValidationConfigError("every schema column needs a string name")
        if field["name"] in names:
            raise ValidationConfigError(f"duplicate schema column {field['name']!r}")
        names.add(field["name"])
        if field.get("type", "string") not in {
            "string",
            "integer",
            "number",
            "boolean",
            "date",
            "datetime",
        }:
            raise ValidationConfigError(f"unsupported schema type for {field['name']!r}")
        if not isinstance(field.get("required", False), bool):
            raise ValidationConfigError(f"required must be boolean for {field['name']!r}")
    return data


def check_schema(table: Table, schema: dict[str, Any]) -> dict[str, Any]:
    """Check column presence, required cells, and observed value types."""

    expected = schema["columns"]
    expected_names = {field["name"] for field in expected}
    actual_names = set(table.columns)
    differences: list[dict[str, Any]] = []

    def add(kind: str, column: str, message: str, row: int | None = None) -> None:
        difference: dict[str, Any] = {"kind": kind, "column": column, "message": message}
        if row is not None:
            difference["row"] = row
        differences.append(difference)

    for field in expected:
        name = field["name"]
        if name not in actual_names:
            add("missing_column", name, "expected column is absent")
            continue
        index = table.column_index(name)
        expected_type = field.get("type", "string")
        for row_offset, row in enumerate(table.rows):
            value = row[index]
            if value == "":
                if field.get("required", False):
                    add("missing_value", name, "required value is empty", row_offset + 2)
                continue
            actual_type = value_kind(value)
            compatible = actual_type == expected_type or (
                expected_type == "number" and actual_type in {"integer", "number"}
            )
            if expected_type != "string" and not compatible:
                add(
                    "type_mismatch",
                    name,
                    f"expected {expected_type}, found {actual_type} at row {row_offset + 2}",
                    row_offset + 2,
                )
    for name in table.columns:
        if name not in expected_names:
            add("unexpected_column", name, "column is not present in schema")

    return {
        "source": table.source,
        "valid": not differences,
        "columns_checked": len(expected),
        "differences": differences,
        "difference_count": len(differences),
    }
