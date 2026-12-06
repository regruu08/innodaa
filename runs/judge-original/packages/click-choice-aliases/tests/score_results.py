"""Offline Harbor verifier scorer for pytest JUnit XML results."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _load_ids(path: Path) -> list[str]:
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, list) or not values:
        raise ValueError(f"{path}: expected nonempty JSON array")
    if len(set(values)) != len(values):
        raise ValueError(f"{path}: duplicate node ID")
    return values


def _parse_junit(xml_path: Path) -> tuple[dict[str, str], list[str], list[str]]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    outcomes: dict[str, str] = {}
    duplicates: list[str] = []
    suite_errors: list[str] = []

    for case in root.iter("testcase"):
        classname = case.attrib.get("classname", "").strip()
        name = case.attrib.get("name", "").strip()
        file_attr = case.attrib.get("file", "").strip().replace("\\", "/")
        if not file_attr and classname:
            file_attr = "/".join(classname.split(".")) + ".py"

        if name == "pytest_collection" or not name:
            if case.find("error") is not None or case.find("failure") is not None:
                suite_errors.append(f"collection_error:{file_attr or classname}")
            continue

        node_id = f"{file_attr}::{name}" if file_attr else name
        if case.find("error") is not None:
            status = "error"
        elif case.find("failure") is not None:
            status = "failed"
        elif case.find("skipped") is not None:
            status = "skipped"
        else:
            status = "passed"

        if node_id in outcomes:
            duplicates.append(node_id)
        outcomes[node_id] = status

    return outcomes, duplicates, suite_errors


def main() -> int:
    tests_dir = Path("/tests")
    logs_dir = Path("/logs/verifier")
    logs_dir.mkdir(parents=True, exist_ok=True)

    feature_ids = _load_ids(tests_dir / "fail_to_pass.json")
    regression_ids = _load_ids(tests_dir / "pass_to_pass.json")
    if set(feature_ids) & set(regression_ids):
        raise ValueError("fail_to_pass.json and pass_to_pass.json overlap")

    xml_path = logs_dir / "step3-combined.xml"
    if not xml_path.is_file():
        fallback_xml = logs_dir / "pytest-results.xml"
        if fallback_xml.is_file():
            xml_path = fallback_xml
        else:
            (logs_dir / "reward.txt").write_text("0.0\n", encoding="utf-8")
            raise FileNotFoundError(f"Missing JUnit XML output: {xml_path}")

    outcomes, duplicates, suite_errors = _parse_junit(xml_path)
    invalid: list[str] = []
    relevant_dups = sorted(set(duplicates) & (set(feature_ids) | set(regression_ids)))
    if relevant_dups:
        invalid.append(f"duplicate_executed_ids:{relevant_dups}")
    if suite_errors:
        invalid.append(f"suite_errors:{suite_errors}")

    feat_map: dict[str, str] = {}
    for nid in feature_ids:
        st = outcomes.get(nid, "missing")
        if st in ("missing", "skipped", "error"):
            invalid.append(f"invalid_feature:{nid}:{st}")
        feat_map[nid] = st

    reg_map: dict[str, str] = {}
    for nid in regression_ids:
        st = outcomes.get(nid, "missing")
        if st in ("missing", "skipped", "error"):
            invalid.append(f"invalid_regression:{nid}:{st}")
        reg_map[nid] = st

    f_pass = sum(1 for st in feat_map.values() if st == "passed")
    r_fail = sum(1 for st in reg_map.values() if st != "passed")

    if invalid or r_fail > 0:
        reward = 0.0
    elif f_pass == len(feature_ids):
        reward = 1.0
    else:
        reward = round(f_pass / len(feature_ids), 6)

    summary = {
        "reward": reward,
        "valid": len(invalid) == 0,
        "feature_total": len(feature_ids),
        "feature_passed": f_pass,
        "feature_failed": len(feature_ids) - f_pass,
        "regression_total": len(regression_ids),
        "regression_passed": len(regression_ids) - r_fail,
        "regression_failed": r_fail,
        "invalid_reasons": invalid,
        "feature_outcomes": feat_map,
        "regression_outcomes": reg_map,
    }
    (logs_dir / "outcome-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (logs_dir / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
