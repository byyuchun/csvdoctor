import json

import pytest

from csvdoctor.cli import main
from csvdoctor.dialect import inspect_dialect, sniff_delimiter
from csvdoctor.errors import TableReadError
from csvdoctor.io import read_table


def test_sniff_semicolon_tab_and_quoted_delimiters():
    assert sniff_delimiter("a;b\n1;2\n") == ";"
    assert sniff_delimiter("a\tb\n1\t2\n") == "\t"
    assert sniff_delimiter('a,b\n"x;y",2\n"z;w",3\n') == ","


def test_auto_delimiter_reads_semicolon_file(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("name;note\nAda;hello\n", encoding="utf-8")
    table = read_table(path, delimiter="auto")
    assert table.columns == ["name", "note"]
    assert table.rows == [["Ada", "hello"]]


def test_encoding_fallback_for_legacy_file(tmp_path):
    path = tmp_path / "latin.csv"
    path.write_bytes("name;city\nJos\xe9;Z\xfcrich\n".encode("latin-1"))
    info = inspect_dialect(path, fallbacks=["latin-1"])
    assert info.encoding == "latin-1"
    assert info.delimiter == ";"
    table = read_table(path, encoding="latin-1", delimiter="auto")
    assert table.rows[0][0] == "José"


def test_dialect_cli_json(tmp_path, capsys):
    path = tmp_path / "data.csv"
    path.write_text("a|b\n1|2\n", encoding="utf-8")
    assert main(["dialect", str(path), "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["delimiter"] == "|"
    assert result["delimiter_name"] == "pipe"


def test_all_failed_encodings_report_candidates(tmp_path):
    path = tmp_path / "binary.csv"
    path.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(TableReadError, match="utf-8-sig, ascii"):
        inspect_dialect(path, fallbacks=["ascii"], sample_bytes=2)


def test_invalid_sample_size_is_rejected(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a\n1\n")
    assert main(["dialect", str(path), "--sample-bytes", "0"]) == 2
