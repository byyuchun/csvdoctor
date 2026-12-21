"""Output helpers shared by command implementations."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from typing import Any, TextIO


def print_json(value: Any, stream: TextIO | None = None) -> None:
    """Print stable, human-readable JSON."""

    output = stream or sys.stdout
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True), file=output)


def print_records(
    records: Sequence[Sequence[object]],
    headers: Sequence[str],
    stream: TextIO | None = None,
) -> None:
    """Print records as an aligned text table."""

    output = stream or sys.stdout
    string_rows = [[str(value) for value in row] for row in records]
    widths = [len(header) for header in headers]
    for row in string_rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))

    def format_row(row: Sequence[str]) -> str:
        return "  ".join(value.ljust(widths[index]) for index, value in enumerate(row)).rstrip()

    print(format_row(headers), file=output)
    print("  ".join("-" * width for width in widths), file=output)
    for row in string_rows:
        print(format_row(row), file=output)
