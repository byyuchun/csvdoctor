import pytest

from csvdoctor.cli import main
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table
from csvdoctor.query import filter_rows, parse_condition, sort_rows


@pytest.fixture
def people(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text(
        "id,name,age,country\n"
        "1,Ada,36,UK\n"
        "2,Grace,41,US\n"
        "3,Alan,,UK\n"
        "4,Margaret,36,US\n"
    )
    return path


def test_conjunctive_numeric_and_text_filters(people):
    table = read_table(people)
    conditions = [parse_condition("age >= 36"), parse_condition("country = US")]
    result = filter_rows(table, conditions)
    assert [row[0] for row in result.rows] == ["2", "4"]


def test_contains_startswith_not_equal_and_regex(people):
    table = read_table(people)
    assert [r[0] for r in filter_rows(table, [parse_condition("name contains ra")]).rows] == [
        "2"
    ]
    assert [r[0] for r in filter_rows(table, [parse_condition("name startswith A")]).rows] == [
        "1",
        "3",
    ]
    assert [r[0] for r in filter_rows(table, [parse_condition("country != UK")]).rows] == [
        "2",
        "4",
    ]
    assert [r[0] for r in filter_rows(table, [parse_condition("name ~= ^A")]).rows] == [
        "1",
        "3",
    ]


def test_numeric_sort_and_empty_values_last(people):
    table = read_table(people)
    ascending = sort_rows(table, "age")
    assert [row[0] for row in ascending.rows] == ["1", "4", "2", "3"]
    descending = sort_rows(table, "age", descending=True)
    assert [row[0] for row in descending.rows] == ["2", "1", "4", "3"]


def test_query_cli_sorts_before_limiting(people, capsys):
    assert main(["query", str(people), "--sort", "age", "--desc", "--limit", "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == ["id,name,age,country", "2,Grace,41,US"]


def test_invalid_condition_and_regex_are_rejected():
    with pytest.raises(ValidationConfigError, match="invalid condition"):
        parse_condition("age >=")
    with pytest.raises(ValidationConfigError, match="invalid filter regex"):
        parse_condition("name ~= [")


def test_negative_limit_is_rejected(people):
    assert main(["query", str(people), "--limit", "-1"]) == 2
