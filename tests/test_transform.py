import pytest

from csvdoctor.cli import main
from csvdoctor.errors import ValidationConfigError
from csvdoctor.io import read_table
from csvdoctor.transform import drop_columns, rename_columns, select_columns


@pytest.fixture
def people(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text('id,first,last,note\n1,Ada,Lovelace,"hello, world"\n2,Grace,Hopper,\n')
    return path


def test_select_reorders_and_preserves_quoted_values(people, capsys):
    assert main(["transform", str(people), "--select", "last,id"]) == 0
    output = capsys.readouterr().out
    assert output.splitlines()[0] == "last,id"
    assert "Lovelace,1" in output
    assert "hello, world" not in output


def test_drop_and_rename_can_be_combined(people, tmp_path):
    output = tmp_path / "renamed.csv"
    assert (
        main(
            [
                "transform",
                str(people),
                "--drop",
                "note",
                "--rename",
                "first=given_name",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    table = read_table(output)
    assert table.columns == ["id", "given_name", "last"]
    assert table.rows[0][1] == "Ada"


def test_rename_collision_is_rejected(people):
    table = read_table(people)
    with pytest.raises(ValidationConfigError, match="duplicate columns"):
        rename_columns(table, {"first": "last"})


def test_unknown_and_duplicate_selection_are_rejected(people):
    table = read_table(people)
    with pytest.raises(Exception, match="was not found"):
        select_columns(table, ["missing"])
    with pytest.raises(ValidationConfigError, match="duplicate"):
        select_columns(table, ["id", "id"])


def test_cannot_drop_all_columns(people):
    table = read_table(people)
    with pytest.raises(Exception, match="cannot drop every column"):
        drop_columns(table, table.columns)


def test_select_and_drop_are_mutually_exclusive(people):
    assert main(["transform", str(people), "--select", "id", "--drop", "last"]) == 2
