import json

import pytest

from csvdoctor.cli import main
from csvdoctor.errors import TableReadError
from csvdoctor.io import read_table


def write_csv(tmp_path, content: str):
    path = tmp_path / "data.csv"
    path.write_text(content, encoding="utf-8")
    return path


def test_inspect_reports_dimensions_duplicates_and_empty_cells(tmp_path, capsys):
    path = write_csv(tmp_path, "name,age,name\nada,36,\ngrace,,1906\n")

    assert main(["inspect", str(path)]) == 0
    output = capsys.readouterr().out
    assert "rows: 2" in output
    assert "columns: 3" in output
    assert "empty cells: 2" in output
    assert "duplicate columns: name" in output


def test_inspect_json_is_machine_readable(tmp_path, capsys):
    path = write_csv(tmp_path, "a,b\n1,2\n")

    assert main(["inspect", str(path), "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["rows"] == 1
    assert result["column_names"] == ["a", "b"]


def test_inconsistent_row_reports_file_and_record(tmp_path):
    path = write_csv(tmp_path, "a,b\n1,2,3\n")

    with pytest.raises(TableReadError, match="has 3 fields; expected 2"):
        read_table(path)


def test_missing_file_is_a_user_error(tmp_path):
    missing = tmp_path / "missing.csv"
    with pytest.raises(TableReadError, match="No such file"):
        read_table(missing)
