import json

import pytest

from csvdoctor.aggregate import frequencies, group_by
from csvdoctor.cli import main
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table


@pytest.fixture
def orders(tmp_path):
    path = tmp_path / "orders.csv"
    path.write_text(
        "country,channel,amount\n"
        "US,web,10\n"
        "US,web,20\n"
        "US,api,\n"
        "CA,web,5\n"
        "CA,api,15\n",
        encoding="utf-8",
    )
    return path


def test_frequencies_sort_by_count_then_value(orders):
    table = read_table(orders)
    result = frequencies(table, "country", limit=10)
    assert [(item["value"], item["count"]) for item in result["values"]] == [
        ("US", 3),
        ("CA", 2),
    ]
    assert result["non_empty"] == 5
    assert result["values"][0]["percent"] == 60.0


def test_groupby_sum_and_mean(orders):
    table = read_table(orders)
    total = group_by(table, ["country"], value_column="amount", operation="sum")
    assert [(row["country"], row["value"]) for row in total["groups"]] == [
        ("CA", 20.0),
        ("US", 30.0),
    ]
    mean = group_by(table, ["country"], value_column="amount", operation="mean")
    assert mean["groups"][1]["value"] == 15.0


def test_groupby_unique_ignores_empty_values(orders):
    table = read_table(orders)
    result = group_by(table, ["country"], value_column="channel", operation="unique")
    assert [row["value"] for row in result["groups"]] == [2, 2]


def test_groupby_cli_json(orders, capsys):
    assert main(["groupby", str(orders), "--by", "country", "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["groups"][0]["rows"] == 2


def test_numeric_aggregation_rejects_non_numbers(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("g,v\na,1\na,nope\n")
    with pytest.raises(ValidationConfigError, match="non-numeric"):
        group_by(read_table(path), ["g"], value_column="v", operation="sum")


def test_sum_requires_value_column(orders):
    with pytest.raises(ValidationConfigError, match="requires"):
        group_by(read_table(orders), ["country"], operation="sum")
