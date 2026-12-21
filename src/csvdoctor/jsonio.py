"""Conversion between CSV tables and JSON records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TextIO

from csvdoctor.errors import TableReadError, ValidationConfigError
from csvdoctor.io import Table
from csvdoctor.types import value_kind


def table_to_records(table: Table, *, coerce: bool = False) -> list[dict[str, Any]]:
    """Convert rows to dictionaries keyed by unique column names."""

    if len(set(table.columns)) != len(table.columns):
        raise ValidationConfigError("JSON objects require unique column names")
    records = []
    for row in table.rows:
        record: dict[str, Any] = {}
        for column, raw in zip(table.columns, row, strict=True):
            if coerce and raw != "":
                kind = value_kind(raw)
                if kind == "integer":
                    record[column] = int(raw)
                elif kind == "number":
                    record[column] = float(raw)
                elif kind == "boolean":
                    record[column] = raw.lower() == "true"
                else:
                    record[column] = raw
            else:
                record[column] = raw
        records.append(record)
    return records


def records_to_table(records: list[dict[str, Any]]) -> Table:
    """Convert flat objects to a table using first-seen key order."""

    if not all(isinstance(record, dict) for record in records):
        raise ValidationConfigError("JSON array input must contain only objects")
    columns: list[str] = []
    for record in records:
        for key in record:
            if not isinstance(key, str):
                raise ValidationConfigError("JSON object keys must be strings")
            if key not in columns:
                columns.append(key)

    rows = []
    for record in records:
        rows.append([json_cell(record.get(column, "")) for column in columns])
    return Table(columns=columns, rows=rows, source="<json>")


def json_cell(value: Any) -> str:
    """Convert scalar JSON values to unambiguous CSV strings."""

    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def write_json(
    table: Table,
    stream: TextIO,
    *,
    json_format: str = "records",
    coerce: bool = False,
) -> None:
    records = table_to_records(table, coerce=coerce)
    if json_format == "jsonl":
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
    elif json_format == "records":
        json.dump(records, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    else:
        raise ValidationConfigError(f"unsupported JSON format {json_format!r}")


def read_json(path: str | Path, *, json_format: str = "records") -> Table:
    """Read a JSON array or JSON Lines file into a table."""

    try:
        text = Path(path).read_text(encoding="utf-8-sig")
        if json_format == "jsonl":
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        elif json_format == "records":
            records = json.loads(text)
        else:
            raise ValidationConfigError(f"unsupported JSON format {json_format!r}")
    except OSError as exc:
        raise TableReadError(f"{path}: {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise TableReadError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(records, list):
        raise ValidationConfigError("JSON input must be an array of objects")
    return records_to_table(records)
