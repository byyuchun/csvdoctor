import json

import pytest

from csvdoctor.cli import main
from csvdoctor.errors import ColumnNotFoundError, ValidationConfigError
from csvdoctor.io import read_table
from csvdoctor.rules import parse_rule
from csvdoctor.validation import validate_table


@pytest.fixture
def people(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text(
        "id,email,age,country\n"
        "1,ada@example.com,36,US\n"
        "1,,17,CA\n"
        "2,grace@example.com,not-a-number,ZZ\n",
        encoding="utf-8",
    )
    return path


def test_parse_rule_rejects_missing_and_unknown_arguments():
    assert str(parse_rule("id:unique")) == "id:unique"
    assert parse_rule("age:min=18").argument == "18"
    with pytest.raises(ValidationConfigError, match="requires an argument"):
        parse_rule("age:min")
    with pytest.raises(ValidationConfigError, match="unknown rule kind"):
        parse_rule("id:magic")
    with pytest.raises(ValidationConfigError, match="requires an integer"):
        parse_rule("name:min_length=nope")


def test_validate_reports_row_numbers_and_returns_one(people, capsys):
    exit_code = main(
        [
            "validate",
            str(people),
            "--rule",
            "id:unique",
            "--rule",
            "email:required",
            "--rule",
            "age:min=18",
            "--rule",
            "country:allowed=US,CA",
            "--format",
            "json",
        ]
    )

    assert exit_code == 1
    report = json.loads(capsys.readouterr().out)
    assert report["valid"] is False
    assert report["violation_count"] == 5
    assert {(item["row"], item["column"]) for item in report["violations"]} == {
        (3, "id"),
        (3, "email"),
        (3, "age"),
        (4, "age"),
        (4, "country"),
    }


def test_valid_input_returns_zero(people, capsys):
    exit_code = main(["validate", str(people), "--rule", "id:required"])
    assert exit_code == 0
    assert "valid; checked 3 row(s)" in capsys.readouterr().out


def test_non_numeric_minimum_is_a_violation(people):
    table = read_table(people)
    report = validate_table(table, [parse_rule("age:max=100")])
    messages = [item["message"] for item in report["violations"]]
    assert messages == ["value must be numeric"]


def test_regex_length_and_type_rules(tmp_path):
    path = tmp_path / "codes.csv"
    path.write_text("code,count\nABC-1,2\nx,3\n", encoding="utf-8")
    table = read_table(path)
    report = validate_table(
        table,
        [
            parse_rule("code:regex=^[A-Z]{3}-[0-9]$"),
            parse_rule("code:min_length=5"),
            parse_rule("count:type=integer"),
        ],
    )
    assert report["violation_count"] == 2
    assert [item["row"] for item in report["violations"]] == [3, 3]


def test_missing_column_is_an_error(people):
    table = read_table(people)
    with pytest.raises(ColumnNotFoundError, match="missing"):
        validate_table(table, [parse_rule("missing:required")])


def test_violation_limit_still_counts_every_failure(people):
    table = read_table(people)
    report = validate_table(table, [parse_rule("email:required")], max_violations=0)
    assert report["violation_count"] == 1
    assert report["violations"] == []
    assert report["truncated"] is True
