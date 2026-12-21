import json

import pytest

from csvdoctor.cli import main
from csvdoctor.config import load_rules_file
from csvdoctor.errors import ValidationConfigError


def test_load_json_string_and_object_rules(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text(
        json.dumps(["id:unique", {"column": "age", "kind": "min", "argument": 18}]),
        encoding="utf-8",
    )
    rules = load_rules_file(path)
    assert [str(rule) for rule in rules] == ["id:unique", "age:min=18"]


def test_load_toml_rules(tmp_path):
    path = tmp_path / "rules.toml"
    path.write_text(
        '[[rule]]\ncolumn = "email"\nkind = "required"\n\n'
        '[[rule]]\ncolumn = "country"\nkind = "allowed"\nargument = "US,CA"\n',
        encoding="utf-8",
    )
    assert [str(rule) for rule in load_rules_file(path)] == [
        "email:required",
        "country:allowed=US,CA",
    ]


def test_validate_combines_file_and_cli_rules(tmp_path, capsys):
    data = tmp_path / "data.csv"
    rules = tmp_path / "rules.json"
    data.write_text("id,age\n1,17\n", encoding="utf-8")
    rules.write_text('["id:required"]', encoding="utf-8")
    assert (
        main(
            [
                "validate",
                str(data),
                "--rules-file",
                str(rules),
                "--rule",
                "age:min=18",
                "--format",
                "json",
            ]
        )
        == 1
    )
    report = json.loads(capsys.readouterr().out)
    assert report["rules_checked"] == 2
    assert report["violation_count"] == 1


def test_empty_and_malformed_rule_files_are_rejected(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("[]", encoding="utf-8")
    with pytest.raises(ValidationConfigError, match="at least one"):
        load_rules_file(empty)
    malformed = tmp_path / "bad.json"
    malformed.write_text("{", encoding="utf-8")
    with pytest.raises(ValidationConfigError, match="invalid rules file"):
        load_rules_file(malformed)


def test_validate_requires_a_rule_source(tmp_path):
    data = tmp_path / "data.csv"
    data.write_text("a\n1\n")
    assert main(["validate", str(data)]) == 2
