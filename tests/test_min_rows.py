import json

from csvdoctor.cli import main


def test_header_only_file_fails_min_rows(tmp_path, capsys):
    path = tmp_path / "empty.csv"
    path.write_text("id,email\n", encoding="utf-8")
    assert (
        main(
            [
                "validate",
                str(path),
                "--rule",
                "id:required",
                "--min-rows",
                "1",
                "--format",
                "json",
            ]
        )
        == 1
    )
    report = json.loads(capsys.readouterr().out)
    assert report["rows_checked"] == 0
    assert report["minimum_rows"] == 1
    assert report["violation_count"] == 1
    assert report["violations"][0]["rule"] == "$table:min_rows=1"


def test_min_rows_zero_preserves_header_only_validation(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("id\n")
    assert main(["validate", str(path), "--rule", "id:required"]) == 0


def test_negative_min_rows_is_rejected(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("id\n1\n")
    assert main(["validate", str(path), "--rule", "id:required", "--min-rows", "-1"]) == 2
