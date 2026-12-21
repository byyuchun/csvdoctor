import json
import xml.etree.ElementTree as ET

from csvdoctor.cli import main
from csvdoctor.reporters import github_annotations, junit_xml


def failing_csv(tmp_path):
    path = tmp_path / "people.csv"
    path.write_text('id,email\n1,\n1,"bad,value"\n', encoding="utf-8")
    return path


def test_github_annotations_escape_messages(tmp_path):
    path = failing_csv(tmp_path)
    assert (
        main(
            [
                "validate",
                str(path),
                "--rule",
                "email:required",
                "--format",
                "github",
            ]
        )
        == 1
    )


def test_github_annotation_contains_file_line_and_escaping():
    report = {
        "source": "data.csv",
        "violation_count": 1,
        "violations": [
            {
                "row": 2,
                "column": "note",
                "rule": "required",
                "message": "line1\nline2 100%",
            }
        ],
        "truncated": False,
    }
    rendered = github_annotations(report)
    assert "file=data.csv,line=2" in rendered
    assert "line1%0Aline2 100%25" in rendered


def test_junit_xml_groups_failures_by_rule(tmp_path):
    path = failing_csv(tmp_path)
    report_path = tmp_path / "report.xml"
    assert (
        main(
            [
                "validate",
                str(path),
                "--rule",
                "id:unique",
                "--rule",
                "email:required",
                "--format",
                "junit",
                "--report-file",
                str(report_path),
            ]
        )
        == 1
    )
    root = ET.fromstring(report_path.read_text())
    assert root.tag == "testsuite"
    assert root.attrib["tests"] == "2"
    assert root.attrib["failures"] == "2"
    assert len(root.findall("testcase/failure")) == 2


def test_json_report_file_can_accompany_github_output(tmp_path):
    path = failing_csv(tmp_path)
    report_path = tmp_path / "report.json"
    assert (
        main(
            [
                "validate",
                str(path),
                "--rule",
                "email:required",
                "--format",
                "github",
                "--report-file",
                str(report_path),
            ]
        )
        == 1
    )
    report = json.loads(report_path.read_text())
    assert report["violation_count"] == 1


def test_successful_junit_has_no_failures(tmp_path):
    path = tmp_path / "good.csv"
    path.write_text("id\n1\n")
    assert main(["validate", str(path), "--rule", "id:required", "--format", "junit"]) == 0
    root = ET.fromstring(
        junit_xml(
            {
                "source": str(path),
                "rules_checked": 1,
                "violations": [],
                "truncated": False,
            }
        )
    )
    assert root.attrib["failures"] == "0"
    assert len(root.findall("testcase")) == 1
