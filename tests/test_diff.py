import json

import pytest

from csvdoctor.cli import main
from csvdoctor.diff import diff_tables
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table


def test_keyed_diff_detects_add_remove_and_field_changes(tmp_path, capsys):
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    old.write_text("id,name,city\n1,Ada,London\n2,Grace,New York\n3,Linus,Helsinki\n")
    new.write_text("id,name,city\n1,Ada,Paris\n2,Grace,New York\n4,Margaret,Boston\n")

    assert main(["diff", str(old), str(new), "--key", "id", "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["rows_added"] == 1
    assert result["rows_removed"] == 1
    assert result["rows_changed"] == 1
    changed = next(item for item in result["changes"] if item["kind"] == "changed")
    assert changed["fields"]["city"] == {"old": "London", "new": "Paris"}


def test_unkeyed_diff_uses_row_multiplicity(tmp_path):
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    old.write_text("a\n1\n1\n2\n")
    new.write_text("a\n1\n3\n")
    result = diff_tables(read_table(old), read_table(new))
    assert result["rows_removed"] == 2
    assert result["rows_added"] == 1


def test_column_changes_are_reported(tmp_path):
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    old.write_text("a,b\n1,2\n")
    new.write_text("a,c\n1,3\n")
    result = diff_tables(read_table(old), read_table(new), key="a")
    assert result["columns_removed"] == ["b"]
    assert result["columns_added"] == ["c"]
    assert result["changed"] is True


def test_duplicate_or_empty_keys_are_rejected(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("id\n1\n1\n")
    with pytest.raises(ValidationConfigError, match="duplicate key"):
        diff_tables(read_table(path), read_table(path), key="id")


def test_fail_on_change_returns_one(tmp_path):
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    old.write_text("a\n1\n")
    new.write_text("a\n2\n")
    assert main(["diff", str(old), str(new), "--fail-on-change"]) == 1
    assert main(["diff", str(old), str(old), "--fail-on-change"]) == 0
