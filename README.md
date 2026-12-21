# csvdoctor

`csvdoctor` is a dependency-free Python command-line tool for inspecting CSV files and catching data-quality problems before they reach a database, report, or production pipeline.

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

## Profiles

`profile` infers integer, decimal, boolean, date, datetime, and string columns while ignoring empty values for type inference. It also reports missing-cell counts, distinct non-empty values, extrema, string lengths, and numeric mean/median.

```bash
csvdoctor profile people.csv
csvdoctor profile people.csv --format json > profile.json
```

A column containing both integers and decimals is inferred as `number`; any incompatible value makes it `string`. Statistics are computed from the full input, so profiles are intended for files that fit in memory.

## Development

```bash
pytest
ruff check .
ruff format --check .
```

The CI workflow runs the same checks on Python 3.10, 3.12, and 3.14.

## License

MIT
