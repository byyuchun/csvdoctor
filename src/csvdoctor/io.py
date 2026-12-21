"""CSV parsing and table representation."""

from __future__ import annotations

import csv
import io
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from csvdoctor.errors import ColumnNotFoundError, TableReadError


@dataclass
class Table:
    """A parsed CSV table stored as string rows."""

    columns: list[str]
    rows: list[list[str]]
    source: str = "<stdin>"
    delimiter: str = ","
    encoding: str = "utf-8-sig"

    @property
    def width(self) -> int:
        return len(self.columns)

    def column_index(self, name: str) -> int:
        matches = [index for index, column in enumerate(self.columns) if column == name]
        if not matches:
            available = ", ".join(self.columns) or "<none>"
            raise ColumnNotFoundError(f"column {name!r} was not found; columns: {available}")
        if len(matches) > 1:
            raise ColumnNotFoundError(f"column {name!r} occurs {len(matches)} times")
        return matches[0]

    def values(self, name: str) -> list[str]:
        index = self.column_index(name)
        return [row[index] for row in self.rows]


def read_table(
    source: str | Path = "-",
    *,
    encoding: str = "utf-8-sig",
    delimiter: str = ",",
) -> Table:
    """Read a strictly rectangular CSV from a path or standard input.

    UTF-8 input accepts a byte-order mark by default. A delimiter must be one
    character, matching the restrictions of Python's CSV parser.
    """

    if delimiter != "auto" and len(delimiter) != 1:
        raise TableReadError("--delimiter must be one character or 'auto'")

    close_stream = source != "-"
    try:
        if close_stream:
            if delimiter == "auto":
                from csvdoctor.dialect import sniff_delimiter, read_sample

                sample, _, _ = read_sample(source, encoding=encoding)
                delimiter = sniff_delimiter(sample)
            with Path(source).open("r", encoding=encoding, newline="") as stream:
                return parse_table(stream, source, delimiter=delimiter, encoding=encoding)
        if delimiter == "auto":
            from csvdoctor.dialect import sniff_delimiter

            text = sys.stdin.read()
            delimiter = sniff_delimiter(text)
            return parse_table(
                io.StringIO(text), source, delimiter=delimiter, encoding=encoding
            )
        return parse_table(sys.stdin, source, delimiter=delimiter, encoding=encoding)    except UnicodeError as exc:
        raise TableReadError(f"{source}: cannot decode input as {encoding}: {exc}") from exc
    except csv.Error as exc:
        raise TableReadError(f"{source}: invalid CSV: {exc}") from exc
    except OSError as exc:
        raise TableReadError(f"{source}: {exc.strerror or exc}") from exc


def parse_table(
    stream: TextIO,
    source: str | Path,
    *,
    delimiter: str,
    encoding: str,
) -> Table:
    """Parse an open CSV stream and validate every row width."""

    reader = csv.reader(stream, delimiter=delimiter, strict=True)
    try:
        columns = next(reader)
    except StopIteration as exc:
        raise TableReadError(f"{source}: CSV input is empty") from exc

    rows: list[list[str]] = []
    for line_number, row in enumerate(reader, start=2):
        if len(row) != len(columns):
            raise TableReadError(
                f"{source}: line {line_number} has {len(row)} fields; expected {len(columns)}"
            )
        rows.append(row)
    return Table(
        columns=columns,
        rows=rows,
        source=str(source),
        delimiter=delimiter,
        encoding=encoding,
    )


def write_table(table: Table, stream: TextIO | None = None) -> None:
    """Write a table using its original delimiter."""

    output = stream or sys.stdout
    writer = csv.writer(output, delimiter=table.delimiter, lineterminator="\n")
    writer.writerow(table.columns)
    writer.writerows(table.rows)


def unique_columns(columns: Iterable[str]) -> list[str]:
    """Return duplicate column labels in first-seen order."""

    seen: set[str] = set()
    duplicates: list[str] = []
    for column in columns:
        if column in seen and column not in duplicates:
            duplicates.append(column)
        seen.add(column)
    return duplicates
