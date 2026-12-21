"""CI-oriented validation report serializers."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


def _github_escape(value: object, *, property_value: bool = False) -> str:
    text = str(value).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if property_value:
        text = text.replace(":", "%3A").replace(",", "%2C")
    return text


def github_annotations(report: dict[str, Any]) -> str:
    """Render violations as GitHub Actions error workflow commands."""

    lines = []
    for violation in report["violations"]:
        source = str(report["source"])
        if source not in {"-", "<stdin>"} and Path(source).is_file():
            location = f"file={_github_escape(source, property_value=True)},line={violation['row']}"
        else:
            location = "line=" + str(violation["row"])
        title = f"csvdoctor {violation['column']} {violation['rule']}"
        message = f"{violation['column']}: {violation['message']}"
        lines.append(
            f"::error {location},title={_github_escape(title, property_value=True)}::"
            f"{_github_escape(message)}"
        )
    if report["truncated"]:
        lines.append(
            f"::warning::Report shows {len(report['violations'])} of "
            f"{report['violation_count']} violations; increase --max-violations for more."
        )
    return "\n".join(lines) + ("\n" if lines else "")


def junit_xml(report: dict[str, Any]) -> str:
    """Render one test case per rule, with failures aggregated by rule."""

    testsuite = ET.Element(
        "testsuite",
        {
            "name": "csvdoctor",
            "tests": str(report["rules_checked"]),
            "failures": str(len({item["rule"] for item in report["violations"]})),
            "errors": "0",
        },
    )
    grouped: dict[str, list[dict[str, Any]]] = {}
    for violation in report["violations"]:
        grouped.setdefault(violation["rule"], []).append(violation)

    rules = list(grouped) or [f"rule-{index + 1}" for index in range(report["rules_checked"])]
    for rule in rules:
        case = ET.SubElement(testsuite, "testcase", {"classname": "csvdoctor", "name": rule})
        for violation in grouped.get(rule, []):
            failure = ET.SubElement(
                case,
                "failure",
                {
                    "message": f"{violation['column']}: {violation['message']}",
                    "type": "DataValidationError",
                },
            )
            failure.text = (
                f"{report['source']}:{violation['row']} "
                f"column={violation['column']} rule={violation['rule']}\n"
                f"{violation['message']}"
            )
    ET.indent(testsuite, space="  ")
    return ET.tostring(testsuite, encoding="unicode", xml_declaration=True) + "\n"


def write_report(report: dict[str, Any], output_format: str) -> str:
    if output_format == "github":
        return github_annotations(report)
    if output_format == "junit":
        return junit_xml(report)
    if output_format == "json":
        return json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    raise ValueError(f"unsupported report format: {output_format}")
