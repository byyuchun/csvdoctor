import pytest

from csvdoctor.cli import main
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table
from csvdoctor.join import join_tables


@pytest.fixture
def tables(tmp_path):
    left_path = tmp_path / "people.csv"
    right_path = tmp_path / "cities.csv"
    left_path.write_text("id,name\n1,Ada\n2,Grace\n3,Alan\n", encoding="utf-8")
    right_path.write_text("person_id,city\n1,London\n2,New York\n4,Boston\n", encoding="utf-8")
    return read_table(left_path), read_table(right_path)


@pytest.mark.parametrize(
    ("how", "ids"),
    [
        ("inner", ["1", "2"]),
        ("left", ["1", "2", "3"]),
        ("right", ["1", "2", ""]),
        ("outer", ["1", "2", "3", ""]),
    ],
)
def test_join_modes(tables, how, ids):
    left, right = tables
    result, summary = join_tables(
        left, right, left_on="id", right_on="person_id", how=how
    )
    id_index = result.column_index("id")
    assert [row[id_index] for row in result.rows] == ids
    assert summary["output_rows"] == len(ids)
    assert "person_id" not in result.columns
    assert result.columns == ["id", "name", "city"]


def test_one_to_many_matches_and_left_order(tables):
    left, right = tables
    right.rows[0][1] = "London"
    right.rows.insert(0, ["1", "Paris"])
    result, _ = join_tables(left, right, left_on="id", right_on="person_id")
    assert len(result.rows) == 3
    assert [row[2] for row in result.rows[:2]] == ["Paris", "London"]


def test_collision_requires_prefixes(tables):
    left, right = tables
    right.columns[1] = "name"
    with pytest.raises(ValidationConfigError, match="duplicate output columns"):
        join_tables(left, right, left_on="id", right_on="person_id")
    result, _ = join_tables(
        left,
        right,
        left_on="id",
        right_on="person_id",
        right_prefix="right_",
    )
    assert "right_name" in result.columns


def test_join_cli_writes_csv(tmp_path, tables):
    left_path = tmp_path / "people.csv"
    right_path = tmp_path / "cities.csv"
    output = tmp_path / "joined.csv"
    assert (
        main(
            [
                "join",
                str(left_path),
                str(right_path),
                "--left-on",
                "id",
                "--right-on",
                "person_id",
                "--how",
                "left",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert len(read_table(output).rows) == 3
