"""Command-line interface for csvdoctor."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from csvdoctor import __version__
from csvdoctor.aggregate import frequencies, group_by
from csvdoctor.clean import clean_table
from csvdoctor.config import load_rules_file
from csvdoctor.dialect import inspect_dialect
from csvdoctor.diff import diff_tables
from csvdoctor.errors import CsvDoctorError
from csvdoctor.inspect import inspect_table
from csvdoctor.io import read_table, write_table
from csvdoctor.join import join_tables
from csvdoctor.jsonio import read_json, write_json
from csvdoctor.output import print_json, print_records
from csvdoctor.profile import profile_table
from csvdoctor.query import filter_rows, parse_condition, sort_rows
from csvdoctor.reporters import write_report
from csvdoctor.rules import parse_rules
from csvdoctor.schema import check_schema, infer_schema, load_schema
from csvdoctor.transform import drop_columns, parse_renames, rename_columns, select_columns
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
        default=[],
        metavar="COLUMN:KIND[=ARGUMENT]",
        help="validation rule; repeat for multiple columns and checks",
    )
    validate_parser.add_argument("--rules-file", help="JSON or TOML file containing rules")
    validate_parser.add_argument(
        "--min-rows",
        type=int,
        default=0,
        help="fail when the CSV has fewer than this many data rows",
    )
    validate_parser.add_argument(
        "--max-violations",
        type=int,
        default=100,
        help="maximum violations included in the report (default: 100)",
    )
    validate_parser.add_argument(
        "--format",
        choices=("text", "json", "github", "junit"),
        default="text",
        help="output format",
    )
    validate_parser.add_argument("--report-file", help="write the selected report to a file")

    schema_parser = subparsers.add_parser("schema", help="infer or check a JSON data contract")
    schema_subparsers = schema_parser.add_subparsers(dest="schema_command", required=True)
    schema_infer = schema_subparsers.add_parser("infer", help="infer a schema from observed data")
    add_input_arguments(schema_infer)
    schema_infer.add_argument("--output", help="write schema to this file instead of stdout")
    schema_check = schema_subparsers.add_parser("check", help="check data against a saved schema")
    add_input_arguments(schema_check)
    schema_check.add_argument("--schema", required=True, help="JSON schema file")
    add_format_argument(schema_check)

    diff_parser = subparsers.add_parser("diff", help="compare two CSV snapshots")
    diff_parser.add_argument("old_path", help="previous CSV file")
    diff_parser.add_argument("new_path", help="current CSV file")
    diff_parser.add_argument("--key", help="unique column used to match rows")
    diff_parser.add_argument("--encoding", default="utf-8-sig", help="input encoding")
    diff_parser.add_argument("--delimiter", default=",", help="one-character field delimiter")
    diff_parser.add_argument(
        "--fail-on-change", action="store_true", help="exit 1 when any difference is found"
    )
    add_format_argument(diff_parser)

    transform_parser = subparsers.add_parser("transform", help="select, drop, or rename columns")
    add_input_arguments(transform_parser)
    transform_parser.add_argument("--select", help="comma-separated columns in output order")
    transform_parser.add_argument("--drop", help="comma-separated columns to remove")
    transform_parser.add_argument(
        "--rename", action="append", default=[], metavar="OLD=NEW", help="rename a column"
    )
    transform_parser.add_argument("--output", "-o", help="output CSV file (default: stdout)")

    query_parser = subparsers.add_parser("query", help="filter, sort, and limit CSV rows")
    add_input_arguments(query_parser)
    query_parser.add_argument(
        "--where",
        action="append",
        default=[],
        metavar="COLUMN OPERATOR VALUE",
        help="filter condition; repeat to require all conditions",
    )
    query_parser.add_argument("--sort", metavar="COLUMN", help="sort by one column")
    query_parser.add_argument("--desc", action="store_true", help="descending sort order")
    query_parser.add_argument("--limit", type=int, help="maximum number of output rows")
    query_parser.add_argument("--output", "-o", help="output CSV file (default: stdout)")

    clean_parser = subparsers.add_parser("clean", help="normalize cells and remove duplicate rows")
    add_input_arguments(clean_parser)
    clean_parser.add_argument("--trim", action="store_true", help="trim every column")
    clean_parser.add_argument("--trim-column", action="append", default=[], help="trim one column")
    clean_parser.add_argument(
        "--empty-alias",
        action="append",
        default=[],
        metavar="VALUE",
        help="replace an exact missing-value alias with an empty cell; repeatable",
    )
    clean_parser.add_argument(
        "--dedupe",
        action="store_true",
        help="remove identical complete rows, keeping the first occurrence",
    )
    clean_parser.add_argument(
        "--dedupe-key",
        help="comma-separated columns whose values identify a duplicate row",
    )
    clean_parser.add_argument("--output", "-o", help="output CSV file (default: stdout)")

    join_parser = subparsers.add_parser("join", help="join two CSV files on matching keys")
    join_parser.add_argument("left_path", help="left CSV file")
    join_parser.add_argument("right_path", help="right CSV file")
    join_parser.add_argument("--left-on", required=True, help="left key column")
    join_parser.add_argument("--right-on", help="right key column (default: --left-on)")
    join_parser.add_argument("--how", choices=("inner", "left", "right", "outer"), default="inner")
    join_parser.add_argument("--left-prefix", default="", help="prefix all left column names")
    join_parser.add_argument("--right-prefix", default="", help="prefix remaining right columns")
    join_parser.add_argument("--encoding", default="utf-8-sig", help="input encoding")
    join_parser.add_argument("--delimiter", default=",", help="one-character field delimiter")
    join_parser.add_argument("--output", "-o", help="output CSV file (default: stdout)")

    freq_parser = subparsers.add_parser("freq", help="show most common values in a column")
    add_input_arguments(freq_parser)
    freq_parser.add_argument("--column", required=True, help="column to count")
    freq_parser.add_argument(
        "--top", type=int, default=20, help="maximum values to show; 0 means all"
    )
    add_format_argument(freq_parser)

    group_parser = subparsers.add_parser("groupby", help="aggregate rows by one or more columns")
    add_input_arguments(group_parser)
    group_parser.add_argument("--by", required=True, help="comma-separated grouping columns")
    group_parser.add_argument(
        "--operation", choices=("count", "unique", "sum", "mean"), default="count"
    )
    group_parser.add_argument("--value-column", help="column for unique, sum, or mean")
    add_format_argument(group_parser)

    convert_parser = subparsers.add_parser("convert", help="convert between CSV and JSON")
    convert_parser.add_argument("path", help="input CSV or JSON file")
    convert_parser.add_argument(
        "--from", dest="from_format", choices=("csv", "json", "jsonl"), default="csv"
    )
    convert_parser.add_argument("--to", choices=("csv", "json", "jsonl"), required=True)
    convert_parser.add_argument(
        "--coerce", action="store_true", help="emit numeric and boolean JSON values"
    )
    convert_parser.add_argument("--output", "-o", help="output file (default: stdout)")
    convert_parser.add_argument("--encoding", default="utf-8-sig", help="CSV input encoding")
    convert_parser.add_argument("--delimiter", default=",", help="CSV input delimiter")

    dialect_parser = subparsers.add_parser("dialect", help="inspect encoding and delimiter")
    dialect_parser.add_argument("path", help="CSV file to sample")
    dialect_parser.add_argument("--encoding", default="utf-8-sig", help="preferred encoding")
    dialect_parser.add_argument(
        "--fallback-encoding", action="append", default=[], help="encoding to try after preferred"
    )
    dialect_parser.add_argument("--sample-bytes", type=int, default=65536)
    add_format_argument(dialect_parser)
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
        if args.min_rows < 0:
            raise CsvDoctorError("--min-rows must not be negative")
        if not args.rule and not args.rules_file:
            raise CsvDoctorError("provide at least one --rule or --rules-file")
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        rules = parse_rules(args.rule)
        if args.rules_file:
            rules.extend(load_rules_file(args.rules_file))
        result = validate_table(
            table, rules, max_violations=args.max_violations, min_rows=args.min_rows
        )
        if args.format in {"json", "github", "junit"}:
            rendered = write_report(result, args.format)
            if rendered:
                print(rendered, end="")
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
        if args.report_file:
            report_format = "junit" if args.report_file.endswith((".xml", ".junit")) else "json"
            with open(args.report_file, "w", encoding="utf-8") as output:
                output.write(write_report(result, report_format))
        return 0 if result["valid"] else 1
    if args.command == "schema":
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        if args.schema_command == "infer":
            schema = infer_schema(table)
            if args.output:
                with open(args.output, "w", encoding="utf-8") as output:
                    json.dump(schema, output, ensure_ascii=False, indent=2)
                    output.write("\n")
                print(f"wrote {len(schema['columns'])} column(s) to {args.output}")
            else:
                print_json(schema)
            return 0
        schema = load_schema(args.schema)
        result = check_schema(table, schema)
        if args.format == "json":
            print_json(result)
        else:
            for difference in result["differences"]:
                location = f":{difference['row']}" if "row" in difference else ""
                print(f"{result['source']}{location}: {difference['message']}")
            print(
                "schema valid"
                if result["valid"]
                else f"{result['difference_count']} schema difference(s)"
            )
        return 0 if result["valid"] else 1
    if args.command == "diff":
        old = read_table(args.old_path, encoding=args.encoding, delimiter=args.delimiter)
        new = read_table(args.new_path, encoding=args.encoding, delimiter=args.delimiter)
        result = diff_tables(old, new, key=args.key)
        if args.format == "json":
            print_json(result)
        else:
            print(
                f"added: {result['rows_added']}  removed: {result['rows_removed']}  "
                f"changed: {result['rows_changed']}"
            )
            for name in result["columns_added"]:
                print(f"column added: {name}")
            for name in result["columns_removed"]:
                print(f"column removed: {name}")
            if args.key:
                for change in result["changes"]:
                    if change["kind"] == "changed":
                        fields = ", ".join(change["fields"])
                        print(f"key {change['key']!r}: changed {fields}")
                    else:
                        print(f"key {change['key']!r}: {change['kind']}")
        return 1 if args.fail_on_change and result["changed"] else 0
    if args.command == "transform":
        if bool(args.select) and bool(args.drop):
            raise CsvDoctorError("--select and --drop cannot be used together")
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        if args.select:
            table = select_columns(table, args.select.split(","))
        elif args.drop:
            table = drop_columns(table, args.drop.split(","))
        renames = parse_renames(args.rename)
        if renames:
            table = rename_columns(table, renames)
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as output:
                write_table(table, output)
        else:
            write_table(table)
        return 0
    if args.command == "query":
        if args.limit is not None and args.limit < 0:
            raise CsvDoctorError("--limit must not be negative")
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        if args.where:
            table = filter_rows(table, [parse_condition(text) for text in args.where])
        if args.sort:
            table = sort_rows(table, args.sort, descending=args.desc)
        if args.limit is not None:
            table.rows = table.rows[: args.limit]
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as output:
                write_table(table, output)
        else:
            write_table(table)
        return 0
    if args.command == "clean":
        if args.dedupe and args.dedupe_key:
            raise CsvDoctorError("--dedupe and --dedupe-key cannot be used together")
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        if args.dedupe_key:
            dedupe_columns = args.dedupe_key.split(",")
        else:
            dedupe_columns = [] if args.dedupe else None
        table, summary = clean_table(
            table,
            trim=args.trim,
            trim_columns=args.trim_column,
            empty_aliases=args.empty_alias,
            deduplicate_columns=dedupe_columns,
        )
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as output:
                write_table(table, output)
        else:
            write_table(table)
        if summary["rows_removed_duplicates"]:
            print(
                f"# removed {summary['rows_removed_duplicates']} duplicate row(s)",
                file=sys.stderr,
            )
        return 0
    if args.command == "join":
        left = read_table(args.left_path, encoding=args.encoding, delimiter=args.delimiter)
        right = read_table(args.right_path, encoding=args.encoding, delimiter=args.delimiter)
        table, summary = join_tables(
            left,
            right,
            left_on=args.left_on,
            right_on=args.right_on or args.left_on,
            how=args.how,
            left_prefix=args.left_prefix,
            right_prefix=args.right_prefix,
        )
        if args.output:
            with open(args.output, "w", encoding="utf-8", newline="") as output:
                write_table(table, output)
        else:
            write_table(table)
        print(f"# {summary['output_rows']} joined row(s)", file=sys.stderr)
        return 0
    if args.command == "freq":
        if args.top < 0:
            raise CsvDoctorError("--top must not be negative")
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        result = frequencies(table, args.column, limit=args.top or None)
        if args.format == "json":
            print_json(result)
        else:
            print_records(
                [
                    (item["value"], item["count"], f"{item['percent']:.2f}%")
                    for item in result["values"]
                ],
                ("value", "count", "percent"),
            )
        return 0
    if args.command == "groupby":
        table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        result = group_by(
            table,
            args.by.split(","),
            value_column=args.value_column,
            operation=args.operation,
        )
        if args.format == "json":
            print_json(result)
        else:
            rows = [
                tuple(record[name] for name in result["keys"]) + (record["rows"], record["value"])
                for record in result["groups"]
            ]
            print_records(
                rows,
                tuple(result["keys"]) + ("rows", args.operation),
            )
        return 0
    if args.command == "convert":
        if args.from_format == "csv":
            table = read_table(args.path, encoding=args.encoding, delimiter=args.delimiter)
        else:
            table = read_json(
                args.path, json_format="records" if args.from_format == "json" else args.from_format
            )
        if args.to == "csv":
            if args.output:
                with open(args.output, "w", encoding="utf-8", newline="") as output:
                    write_table(table, output)
            else:
                write_table(table)
        elif args.output:
            with open(args.output, "w", encoding="utf-8") as output:
                write_json(table, output, json_format=args.to, coerce=args.coerce)
        else:
            write_json(table, sys.stdout, json_format=args.to, coerce=args.coerce)
        return 0
    if args.command == "dialect":
        info = inspect_dialect(
            args.path,
            encoding=args.encoding,
            fallbacks=args.fallback_encoding,
            sample_bytes=args.sample_bytes,
        )
        result = info.as_dict()
        if args.format == "json":
            print_json(result)
        else:
            print(f"encoding: {result['encoding']}")
            print(f"delimiter: {result['delimiter_name']} ({result['delimiter']!r})")
            print(f"sampled bytes: {result['sample_bytes']}")
        return 0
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
