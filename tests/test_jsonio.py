import json

import pytest

from csvdoctor.cli import main
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table
from csvdoctor.jsonio import read_json, records_to_table, table_to_records


def test_csv_to_json_with_optional_type_coercion(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("id,active,score,note\n1,true,2.5,\n", encoding="utf-8")
    table = read_table(path)
    assert table_to_records(table)[0]["id"] == "1"
    record = table_to_records(table, coerce=True)[0]
    assert record == {"id": 1, "active": True, "score": 2.5, "note": ""}


def test_jsonl_output_and_input_round_trip(tmp_path, capsys):
    source = tmp_path / "data.csv"
    output = tmp_path / "data.jsonl"
    source.write_text("a,b\n1,x\n2,y\n", encoding="utf-8")
    assert main(["convert", str(source), "--to", "jsonl", "--coerce", "-o", str(output)]) == 0
    lines = output.read_text().splitlines()
    assert [json.loads(line) for line in lines] == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    table = read_json(output, json_format="jsonl")
    assert table.rows == [["1", "x"], ["2", "y"]]


def test_json_array_to_csv_cli(tmp_path):
    source = tmp_path / "data.json"
    output = tmp_path / "data.csv"
    source.write_text('[{"a": 1, "b": true}, {"a": 2}]', encoding="utf-8")
    assert (
        main(["convert", str(source), "--from", "json", "--to", "csv", "-o", str(output)])
        == 0
    )
    table = read_table(output)
    assert table.columns == ["a", "b"]
    assert table.rows == [["1", "true"], ["2", ""]]


def test_nested_json_values_are_serialized_into_cells():
    table = records_to_table([{"a": {"x": 1}, "b": [1, 2]}])
    assert table.rows == [['{"x":1}', "[1,2]"]]


def test_duplicate_csv_columns_cannot_become_json_objects(tmp_path):
    path = tmp_path / "dupes.csv"
    path.write_text("a,a\n1,2\n")
    with pytest.raises(ValidationConfigError, match="unique column names"):
        table_to_records(read_table(path))


def test_invalid_json_array_records_are_rejected():
    with pytest.raises(ValidationConfigError, match="only objects"):
        records_to_table([1, 2])
