import json

from csvdoctor.cli import main
from csvdoctor.types import infer_type, value_kind


def test_value_kind_supports_common_data_types():
    assert value_kind("42") == "integer"
    assert value_kind("3.5") == "number"
    assert value_kind("true") == "boolean"
    assert value_kind("2026-12-21") == "date"
    assert value_kind("2026-12-21T10:00:00Z") == "datetime"
    assert value_kind("unknown") == "string"


def test_infer_type_ignores_empty_values_and_mixes_numbers():
    assert infer_type(["1", "2", ""]) == "integer"
    assert infer_type(["1", "2.5", ""]) == "number"
    assert infer_type(["1", "two"]) == "string"
    assert infer_type(["", ""]) == "empty"


def test_profile_reports_numeric_and_text_statistics(tmp_path, capsys):
    path = tmp_path / "people.csv"
    path.write_text(
        "name,age,joined\nAda,36,2020-01-01\nGrace,,2021-02-03\nAda,41,2022-03-04\n",
        encoding="utf-8",
    )

    assert main(["profile", str(path), "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    by_name = {column["name"]: column for column in result["columns"]}
    assert by_name["age"]["type"] == "integer"
    assert by_name["age"]["empty"] == 1
    assert by_name["age"]["min"] == 36
    assert by_name["age"]["max"] == 41
    assert by_name["age"]["mean"] == 38.5
    assert by_name["name"]["unique"] == 2
    assert by_name["name"]["max_length"] == 5
    assert by_name["joined"]["type"] == "date"


def test_profile_text_output_contains_columns(tmp_path, capsys):
    path = tmp_path / "empty.csv"
    path.write_text("a,b\n1,x\n", encoding="utf-8")

    assert main(["profile", str(path)]) == 0
    output = capsys.readouterr().out
    assert "a" in output and "integer" in output
    assert "b" in output and "string" in output
