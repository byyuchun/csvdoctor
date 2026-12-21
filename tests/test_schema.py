import json

import pytest

from csvdoctor.cli import main
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table
from csvdoctor.schema import check_schema, infer_schema, load_schema


def test_infer_schema_uses_numeric_widening_and_string_fallback(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("count,score,empty\n1,2.5,\n2,3,\n", encoding="utf-8")
    table = read_table(path)
    schema = infer_schema(table)
    fields = {field["name"]: field for field in schema["columns"]}
    assert fields["count"]["type"] == "integer"
    assert fields["score"]["type"] == "number"
    assert fields["empty"]["type"] == "string"


def test_schema_round_trip_and_drift_detection(tmp_path, capsys):
    source = tmp_path / "data.csv"
    schema_path = tmp_path / "schema.json"
    source.write_text("id,age\n1,36\n2,41\n", encoding="utf-8")

    assert main(["schema", "infer", str(source), "--output", str(schema_path)]) == 0
    assert schema_path.exists()
    assert main(["schema", "check", str(source), "--schema", str(schema_path)]) == 0
    capsys.readouterr()

    drifted = tmp_path / "drifted.csv"
    drifted.write_text("id,age,extra\n1,old,x\n", encoding="utf-8")
    assert (
        main(["schema", "check", str(drifted), "--schema", str(schema_path), "--format", "json"])
        == 1
    )
    report = json.loads(capsys.readouterr().out)
    kinds = {(item["kind"], item["column"]) for item in report["differences"]}
    assert kinds == {("type_mismatch", "age"), ("unexpected_column", "extra")}


def test_missing_required_column_and_value(tmp_path):
    schema = {
        "columns": [
            {"name": "id", "type": "integer", "required": True},
            {"name": "email", "type": "string", "required": True},
        ]
    }
    path = tmp_path / "data.csv"
    path.write_text('id\n""\n', encoding="utf-8")
    report = check_schema(read_table(path), schema)
    assert report["valid"] is False
    assert [item["kind"] for item in report["differences"]] == [
        "missing_value",
        "missing_column",
    ]


def test_number_schema_accepts_integers():
    table = read_table_from_text("value\n1\n2.5\n")
    schema = {"columns": [{"name": "value", "type": "number"}]}
    assert check_schema(table, schema)["valid"] is True


def read_table_from_text(text: str):
    import io

    from csvdoctor.io import parse_table

    return parse_table(io.StringIO(text), "<test>", delimiter=",", encoding="utf-8")


def test_invalid_schema_is_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"columns": [{"name": "id", "type": "uuid"}]}', encoding="utf-8")
    with pytest.raises(ValidationConfigError, match="unsupported schema type"):
        load_schema(path)
