"""Column-oriented table transformations."""

from __future__ import annotations

from csvdoctor.errors import ColumnNotFoundError, ValidationConfigError
from csvdoctor.io import Table


def select_columns(table: Table, names: list[str]) -> Table:
    """Project columns in the requested order without duplicating names."""

    if not names:
        raise ValidationConfigError("at least one --select column is required")
    if len(set(names)) != len(names):
        raise ValidationConfigError("--select contains a duplicate column")
    indices = [table.column_index(name) for name in names]
    return Table(
        columns=names.copy(),
        rows=[[row[index] for index in indices] for row in table.rows],
        source=table.source,
        delimiter=table.delimiter,
        encoding=table.encoding,
    )


def rename_columns(table: Table, renames: dict[str, str]) -> Table:
    """Rename columns atomically after validating sources and targets."""

    resolved: dict[int, str] = {}
    for old, new in renames.items():
        if not new:
            raise ValidationConfigError("new column names must not be empty")
        resolved[table.column_index(old)] = new

    new_columns = [resolved.get(index, name) for index, name in enumerate(table.columns)]
    duplicates = sorted({name for name in new_columns if new_columns.count(name) > 1})
    if duplicates:
        raise ValidationConfigError(
            "renaming would create duplicate columns: " + ", ".join(duplicates)
        )
    return Table(
        columns=new_columns,
        rows=[row.copy() for row in table.rows],
        source=table.source,
        delimiter=table.delimiter,
        encoding=table.encoding,
    )


def parse_renames(values: list[str]) -> dict[str, str]:
    """Parse repeatable ``OLD=NEW`` rename assignments."""

    result: dict[str, str] = {}
    for value in values:
        old, separator, new = value.partition("=")
        if not separator or not old or not new:
            raise ValidationConfigError(f"invalid rename {value!r}; expected OLD=NEW")
        if old in result:
            raise ValidationConfigError(f"column {old!r} is renamed more than once")
        result[old] = new
    return result


def drop_columns(table: Table, names: list[str]) -> Table:
    """Remove named columns, rejecting unknown names and empty results."""

    drop = set(names)
    for name in drop:
        table.column_index(name)
    retained = [name for name in table.columns if name not in drop]
    if not retained:
        raise ColumnNotFoundError("cannot drop every column")
    indices = [index for index, name in enumerate(table.columns) if name not in drop]
    return Table(
        columns=retained,
        rows=[[row[index] for index in indices] for row in table.rows],
        source=table.source,
        delimiter=table.delimiter,
        encoding=table.encoding,
    )
