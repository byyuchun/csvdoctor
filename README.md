# csvdoctor

`csvdoctor` is a Python command-line tool for inspecting CSV files and catching data-quality problems before they reach a database, report, or production pipeline. It has no runtime dependencies on Python 3.11+; Python 3.10 uses the small `tomli` backport for TOML rule files.

## Install

```bash
pip install .
# or, for development:
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

## Quick start

```bash
csvdoctor inspect people.csv
csvdoctor inspect people.csv --format json
cat people.csv | csvdoctor inspect
```

Example text output:

```text
source: people.csv
rows: 2
columns: 3
empty cells: 0
duplicate columns: none
#  column
-  ------
1  name
2  age
3  city
```

JSON output is stable and suitable for scripts:

```json
{
  "column_names": ["name", "age", "city"],
  "columns": 3,
  "duplicate_columns": [],
  "empty_cells": 0,
  "rows": 2,
  "source": "people.csv"
}
```

Use `--encoding` for non-UTF-8 files and `--delimiter` for files such as semicolon-separated exports. UTF-8 byte-order marks are stripped automatically. Malformed quoting, undecodable input, and rows with the wrong number of fields produce a nonzero exit status and a readable error on stderr.

### Encoding and delimiter discovery

Use `--delimiter auto` with any CSV-reading command to infer comma, semicolon, tab, or pipe separators. For legacy exports, inspect a bounded sample and try explicit fallback encodings:

```bash
csvdoctor dialect export.csv --fallback-encoding latin-1 --format json
csvdoctor inspect export.csv --encoding latin-1 --delimiter auto
```

Detection only tries encodings you explicitly list; it never changes global locale settings. Verify the detected dialect before processing an unfamiliar export, especially single-column files where comma is the conservative fallback.

## Profiles

`profile` infers integer, decimal, boolean, date, datetime, and string columns while ignoring empty values for type inference. It also reports missing-cell counts, distinct non-empty values, extrema, string lengths, and numeric mean/median.

```bash
csvdoctor profile people.csv
csvdoctor profile people.csv --format json > profile.json
```

A column containing both integers and decimals is inferred as `number`; any incompatible value makes it `string`. Statistics are computed from the full input, so profiles are intended for files that fit in memory.

## Validation

Repeat `--rule` to check a file. The command exits `1` when any rule fails and `2` for invalid arguments, missing columns, or unreadable CSV, making it suitable for CI. Add `--min-rows 1` to reject a header-only export even when every row-level rule vacuously passes.

```bash
csvdoctor validate people.csv \
  --rule 'id:unique' \
  --rule 'email:required' \
  --rule 'age:min=18' \
  --rule 'country:allowed=US,CA' \
  --rule 'email:regex=^[^@]+@example\.com$'
```

Supported rules:

| Rule | Argument | Behavior |
| --- | --- | --- |
| `required` | none | Reject empty cells |
| `unique` | none | Reject duplicate non-empty values |
| `min_length`, `max_length` | integer | Check character length |
| `min`, `max` | number | Check numeric bounds and reject non-numeric values |
| `regex` | regular expression | Search for a matching pattern |
| `allowed` | comma-separated values | Restrict values to a categorical set |
| `type` | `integer`, `number`, `boolean`, `date`, `datetime`, or `string` | Check inferred value type |

Violations include the CSV line number (the header is line 1), column, rule, and a readable message. Empty values skip every rule except `required`. Use `--format json` for machine-readable reports and `--max-violations` to limit the details without changing the total failure count.

### Rules files

Keep contracts in version control with `--rules-file`. JSON supports compact strings or objects; TOML uses repeated `[[rule]]` tables:

```bash
csvdoctor validate people.csv --rules-file examples/people-rules.toml
csvdoctor validate people.csv --rules-file rules.json --rule 'updated_at:required'
```

```json
[
  "id:required",
  "id:unique",
  {"column": "age", "kind": "min", "argument": 18}
]
```

File rules and extra `--rule` flags are combined. Invalid syntax, unknown rule kinds, missing arguments, and empty rule lists exit `2` before validation.

### GitHub Actions and JUnit

Use native annotations in GitHub Actions or publish JUnit results in any CI system:

```bash
csvdoctor validate data.csv --rules-file rules.toml --format github
csvdoctor validate data.csv --rules-file rules.toml --format junit --report-file junit.xml
csvdoctor validate data.csv --rule 'id:unique' --format github --report-file results.json
```

`github` emits escaped `::error` workflow commands with file and line metadata. `junit` creates one test case per rule and aggregates row failures. `--report-file` writes JSON for non-XML suffixes and JUnit for `.xml`/`.junit`, independently of the console format. Validation failures still exit `1`, so CI fails after reports are written.

## Schema contracts

Infer a reusable JSON schema from a known-good export, commit it, and check future files for column and type drift:

```bash
csvdoctor schema infer people.csv --output people.schema.json
csvdoctor schema check new-people.csv --schema people.schema.json
csvdoctor schema check new-people.csv --schema people.schema.json --format json
```

Inference produces `schema_version: 1` and one field per column. Set `"required": true` on a field to reject empty cells as well. Checking reports missing columns, unexpected columns, missing required values, and incompatible values; it exits `1` when differences are found. A `number` field accepts both integers and decimal values.

## Snapshot diffs

Compare exports after a pipeline run:

```bash
csvdoctor diff yesterday.csv today.csv --key id
csvdoctor diff yesterday.csv today.csv --key id --format json
csvdoctor diff baseline.csv current.csv --fail-on-change
```

With `--key`, rows are matched by a unique, non-empty key and the report identifies added, removed, and changed rows and fields. Without a key, complete rows are compared as a multiset, which also accounts for duplicate rows. Added and removed columns are always reported. The normal exit status is `0`; `--fail-on-change` returns `1` when data or schema changes are detected.

## Column transforms

Project, remove, and rename columns in one streaming-friendly command (the current implementation loads rows into memory):

```bash
csvdoctor transform people.csv --select id,email,country > contact.csv
csvdoctor transform people.csv --drop internal_note --rename email=contact_email -o clean.csv
```

`--select` controls both inclusion and order, while `--drop` removes named columns. They cannot be combined. Repeat `--rename OLD=NEW` for multiple renames; unknown columns, duplicate selections, empty names, and rename collisions are rejected before output is written. CSV quoting and the input delimiter are preserved.

## Filter, sort, and limit

Use `query` for safe, declarative row selection. Conditions are parsed as data, never passed to Python `eval`.

```bash
csvdoctor query people.csv --where 'age >= 18' --where 'country = US'
csvdoctor query people.csv --where 'email ~= @example\.com$' --sort joined --desc --limit 100
csvdoctor query people.csv --where 'name startswith A' -o filtered.csv
```

Operators are `=`, `!=`, `>`, `>=`, `<`, `<=`, `contains`, `startswith`, and `~=` (regular-expression search). Put spaces around the operator. Numeric ordering is used when both values are finite numbers; otherwise comparison is lexical. Repeat `--where` to require every condition. Empty sort values appear last in either direction, and `--limit` is applied after filtering and sorting.

## Cleaning

Normalize messy exports before validation or loading:

```bash
csvdoctor clean raw.csv --trim --empty-alias N/A --empty-alias NULL --dedupe -o clean.csv
csvdoctor clean versions.csv --trim-column id --dedupe-key id -o latest-id.csv
```

Trimming happens before missing-value normalization and deduplication, so ` Ada ` and `Ada` become duplicates. Use `--trim` for every column or repeat `--trim-column` for selected columns. `--dedupe` compares complete rows; `--dedupe-key id,email` compares only those columns. The first occurrence is retained and the number removed is written to stderr, keeping stdout as valid CSV.

## Joins

Combine two exports by key without leaving the shell:

```bash
csvdoctor join people.csv cities.csv --left-on id --right-on person_id --how left
csvdoctor join orders.csv customers.csv --left-on customer_id --right-on id \
  --right-prefix customer_ -o enriched.csv
```

`--how` supports `inner` (default), `left`, `right`, and `outer`. Rows follow left-file order; unmatched right rows are appended for right and outer joins. The right key is omitted from the output, and unmatched fields are empty. Duplicate keys on the right intentionally produce multiple matches. If other column names collide, set `--left-prefix` or `--right-prefix`; the command fails rather than silently overwriting data.

## Frequencies and grouped aggregates

Inspect categorical distributions with `freq`:

```bash
csvdoctor freq people.csv --column country --top 10
csvdoctor freq people.csv --column country --format json
```

Values are ordered by descending count and then alphabetically. Empty cells are excluded, and percentages use non-empty values as the denominator. `--top 0` includes every distinct value.

Use `groupby` for summaries by one or more comma-separated columns:

```bash
csvdoctor groupby orders.csv --by country --operation sum --value-column amount
csvdoctor groupby orders.csv --by country,channel --operation unique --value-column customer_id
```

Operations are `count` (rows per group), `unique` (distinct non-empty values), `sum`, and `mean`. Sum and mean reject non-numeric non-empty values. Both commands support text tables and JSON.

## JSON conversion

Move data between CSV, a JSON array of objects, and JSON Lines:

```bash
csvdoctor convert people.csv --to json --coerce -o people.json
csvdoctor convert people.csv --to jsonl -o people.jsonl
csvdoctor convert people.json --from json --to csv -o people.csv
csvdoctor convert events.jsonl --from jsonl --to csv
```

Without `--coerce`, CSV values remain strings and empty cells remain `""`; with it, integers, finite decimals, and booleans become their JSON equivalents. JSON input uses the union of object keys in first-seen order, fills missing keys with empty cells, writes booleans as `true`/`false`, and serializes nested objects and arrays as compact JSON strings. CSV columns must be unique when emitting JSON objects.

## Development

```bash
pytest
ruff check .
ruff format --check .
```

The CI workflow runs the same checks on Python 3.10, 3.12, and 3.14.

## License

MIT
