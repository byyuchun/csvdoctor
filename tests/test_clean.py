from csvdoctor.clean import clean_table, deduplicate, normalize_empty_values, trim_values
from csvdoctor.cli import main
from csvdoctor.io import read_table


def test_trim_selected_columns_and_empty_aliases(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("id,name,note\n 1 , Ada ,N/A\n2,Grace,NULL\n", encoding="utf-8")
    table = read_table(path)
    trimmed = trim_values(table, ["name"])
    assert trimmed.rows[0] == [" 1 ", "Ada", "N/A"]
    normalized = normalize_empty_values(trimmed, ["N/A", "NULL"])
    assert normalized.rows[0][2] == ""
    assert normalized.rows[1][2] == ""


def test_dedupe_by_key_keeps_first_occurrence(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("id,version\n1,old\n1,new\n2,current\n", encoding="utf-8")
    table = read_table(path)
    result, removed = deduplicate(table, ["id"])
    assert removed == 1
    assert result.rows == [["1", "old"], ["2", "current"]]


def test_full_row_dedupe_counts_duplicate_multiplicity(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a,b\n1,x\n1,x\n1,x\n", encoding="utf-8")
    table = read_table(path)
    result, removed = deduplicate(table)
    assert removed == 2
    assert result.rows == [["1", "x"]]


def test_clean_cli_applies_operations_in_order(tmp_path, capsys):
    source = tmp_path / "data.csv"
    output = tmp_path / "clean.csv"
    source.write_text("id,name\n1, Ada \n1,Ada\n", encoding="utf-8")
    assert main(["clean", str(source), "--trim", "--dedupe", "--output", str(output)]) == 0
    assert read_table(output).rows == [["1", "Ada"]]
    assert "removed 1 duplicate row" in capsys.readouterr().err


def test_dedupe_modes_are_mutually_exclusive(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("id\n1\n")
    assert main(["clean", str(path), "--dedupe", "--dedupe-key", "id"]) == 2
