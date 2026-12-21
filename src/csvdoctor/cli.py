"""Command-line interface for csvdoctor."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from csvdoctor import __version__
from csvdoctor.errors import CsvDoctorError
from csvdoctor.inspect import inspect_table
from csvdoctor.io import read_table
from csvdoctor.output import print_json, print_records
from csvdoctor.profile import profile_table
from csvdoctor.rules import parse_rules
from csvdoctor.validation import validate_table


def add_input_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("path", nargs="?", default="-", help="CSV file (default: standard input)")
    parser.add_argument(
        "--encoding", default="utf-8-sig", help="input encoding (default: utf-8-sig)"
    )
    parser.add_argument("--delimiter", default=",", help="one-character field delimiter")


def add_format_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csvdoctor",
        description="Inspect and validate CSV data in development and CI.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="show CSV dimensions and column names")
    add_input_arguments(inspect_parser)
    add_format_argument(inspect_parser)

    profile_parser = subparsers.add_parser("profile", help="profile column types and statistics")
    add_input_arguments(profile_parser)
    add_format_argument(profile_parser)

    validate_parser = subparsers.add_parser("validate", help="check reusable data-quality rules")
    add_input_arguments(validate_parser)
    validate_parser.add_argument(
        "--rule",
        action="append",
        required=True,
        default=[],
        metavar="COLUMN:KIND[=ARGUMENT]",
        help="validation rule; repeat for multiple columns and checks",
    )
    validate_parser.add_argument(
        "--max-violations",
        type=int,
        default=100,
        help="maximum violations included in the report (default: 100)",
    )
    add_format_argument(validate_parser)
    return parser


def run(args: argparse.Namespace) -> int:
    if args.command == "inspect":
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        result = inspect_table(table)
        if args.format == "json":
            print_json(result)
        else:
            print(f"source: {result['source']}")
            print(f"rows: {result['rows']}")
            print(f"columns: {result['columns']}")
            print(f"empty cells: {result['empty_cells']}")
            duplicates = result["duplicate_columns"]
            print(f"duplicate columns: {', '.join(duplicates) if duplicates else 'none'}")
            print_records(
                [(index, name) for index, name in enumerate(table.columns, start=1)],
                ("#", "column"),
            )
        return 0
    if args.command == "profile":
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        result = profile_table(table)
        if args.format == "json":
            print_json(result)
        else:
            rows = [
                (
                    column["name"],
                    column["type"],
                    column["empty"],
                    column["unique"],
                    column.get("min", ""),
                    column.get("max", ""),
                )
                for column in result["columns"]
            ]
            print_records(rows, ("column", "type", "empty", "unique", "min", "max"))
        return 0
    if args.command == "validate":
        if args.max_violations < 0:
            raise CsvDoctorError("--max-violations must not be negative")
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        rules = parse_rules(args.rule)
        result = validate_table(table, rules, max_violations=args.max_violations)
        if args.format == "json":
            print_json(result)
        else:
            for violation in result["violations"]:
                print(
                    f"{result['source']}:{violation['row']}:{violation['column']}: "
                    f"{violation['message']} ({violation['rule']})"
                )
            summary = "valid" if result["valid"] else f"{result['violation_count']} violation(s)"
            print(
                f"{summary}; checked {result['rows_checked']} row(s) "
                f"against {result['rules_checked']} rule(s)"
            )
            if result["truncated"]:
                print("report truncated; use --max-violations to include more")
        return 0 if result["valid"] else 1
    raise CsvDoctorError(f"unknown command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except CsvDoctorError as exc:
        print(f"csvdoctor: error: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
