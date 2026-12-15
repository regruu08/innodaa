"""Offline behavioral test outcome parsing and Track 1 reward scoring."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ALLOWED_OUTCOMES = frozenset({"passed", "failed", "error", "skipped"})


@dataclass(frozen=True)
class ScoreReport:
    """Validated reward computation from fail_to_pass and pass_to_pass manifests."""

    reward: float
    valid: bool
    feature_total: int
    feature_passed: int
    feature_failed: int
    regression_total: int
    regression_passed: int
    regression_failed: int
    invalid_reasons: list[str]
    feature_outcomes: dict[str, str]
    regression_outcomes: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        """Convert to JSON-serializable report dictionary."""
        return {
            "reward": self.reward,
            "valid": self.valid,
            "feature_total": self.feature_total,
            "feature_passed": self.feature_passed,
            "feature_failed": self.feature_failed,
            "regression_total": self.regression_total,
            "regression_passed": self.regression_passed,
            "regression_failed": self.regression_failed,
            "invalid_reasons": self.invalid_reasons,
            "feature_outcomes": self.feature_outcomes,
            "regression_outcomes": self.regression_outcomes,
        }


def load_manifest_ids(path: Path) -> list[str]:
    """Load and validate a nonempty manifest of unique, trimmed pytest node IDs."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError(f"{path}: expected nonempty JSON array")
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in data:
        if not isinstance(item, str) or not item.strip() or item != item.strip():
            raise ValueError(f"{path}: invalid node ID {item!r}")
        if item in seen:
            raise ValueError(f"{path}: duplicate node ID {item!r}")
        seen.add(item)
        cleaned.append(item)
    return cleaned


def _classname_to_file(classname: str) -> str:
    """Convert pytest JUnit classname like 'tests.test_options' to file path."""
    parts = classname.split(".")
    if not parts:
        return ""
    if parts[0] == "tests":
        return "/".join(parts) + ".py"
    return "/".join(parts) + ".py"


def parse_junit_outcomes(
    xml_path: Path,
    expected_ids: list[str] | None = None,
) -> tuple[dict[str, str], list[str], list[str]]:
    """Parse JUnit XML produced by pytest into node_id -> outcome status.

    Returns (outcomes_map, duplicate_ids, suite_errors).
    """
    tree = ET.parse(xml_path)
    root = tree.getroot()
    outcomes: dict[str, str] = {}
    duplicates: list[str] = []
    suite_errors: list[str] = []

    if root.tag not in {"testsuites", "testsuite"}:
        suite_errors.append("unexpected_junit_root")

    identifiers: dict[tuple[str, str], str] = {}
    for node_id in expected_ids or []:
        head, bracket, parameter = node_id.partition("[")
        filename, *names = head.split("::")
        if not names or not all(names):
            continue
        classname = ".".join([filename.removesuffix(".py").replace("/", "."), *names[:-1]])
        identifiers[classname, names[-1] + bracket + parameter] = node_id

    for suite in root.iter("testsuite"):
        if int(suite.attrib.get("errors", "0") or 0) > 0:
            suite_errors.append("pytest_suite_error")

    for case in root.iter("testcase"):
        classname = case.attrib.get("classname", "").strip()
        name = case.attrib.get("name", "").strip()
        file_attr = case.attrib.get("file", "").strip().replace("\\", "/")

        if not file_attr and classname:
            file_attr = _classname_to_file(classname)

        if name == "pytest_collection" or not name:
            suite_errors.append(f"invalid_testcase:{file_attr or classname}")
            continue

        node_id = f"{file_attr}::{name}" if file_attr else name
        if expected_ids and (classname, name) not in identifiers:
            suite_errors.append(f"unknown_testcase:{classname}::{name}")
        node_id = identifiers.get((classname, name), node_id)
        if file_attr and case.get("file") and file_attr != node_id.partition("::")[0]:
            suite_errors.append(f"inconsistent_testcase:{node_id}")

        if case.find("error") is not None:
            status = "error"
            if name.startswith("test_") is False and "::" not in node_id:
                suite_errors.append(f"non_test_error:{node_id}")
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


def compute_reward(
    fail_to_pass_ids: list[str],
    pass_to_pass_ids: list[str],
    executed_outcomes: dict[str, str],
    duplicate_ids: list[str] | None = None,
    suite_errors: list[str] | None = None,
) -> ScoreReport:
    """Compute Track 1 reward from manifest IDs and observed per-test outcomes.

    Rules:
    - Any missing, skipped, errored, or duplicate manifest test invalidates the run (reward 0.0).
    - If any regression (pass_to_pass) fails, reward is 0.0.
    - Otherwise reward is passed_feature_count / total_feature_count (1.0 when all pass).
    """
    invalid_reasons: list[str] = []
    f_set = set(fail_to_pass_ids)
    r_set = set(pass_to_pass_ids)

    if not fail_to_pass_ids or not pass_to_pass_ids:
        invalid_reasons.append("empty_manifest")
    if len(f_set) != len(fail_to_pass_ids) or len(r_set) != len(pass_to_pass_ids):
        invalid_reasons.append("duplicate_manifest_id")
    if f_set & r_set:
        invalid_reasons.append("overlapping_manifests")
    if duplicate_ids:
        relevant_dups = sorted(set(duplicate_ids) & (f_set | r_set))
        if relevant_dups:
            invalid_reasons.append(f"duplicate_executed_ids:{relevant_dups}")
    if suite_errors:
        invalid_reasons.append(f"suite_errors:{suite_errors}")
    if set(executed_outcomes) - (f_set | r_set):
        invalid_reasons.append("unexpected_test_results")

    feature_outcomes: dict[str, str] = {}
    regression_outcomes: dict[str, str] = {}

    for node_id in fail_to_pass_ids:
        status = executed_outcomes.get(node_id)
        if status is None:
            invalid_reasons.append(f"missing_feature_test:{node_id}")
            feature_outcomes[node_id] = "missing"
        elif status not in ALLOWED_OUTCOMES:
            invalid_reasons.append(f"unknown_outcome:{node_id}:{status}")
            feature_outcomes[node_id] = status
        else:
            if status in ("skipped", "error"):
                invalid_reasons.append(f"invalid_feature_status:{node_id}:{status}")
            feature_outcomes[node_id] = status

    for node_id in pass_to_pass_ids:
        status = executed_outcomes.get(node_id)
        if status is None:
            invalid_reasons.append(f"missing_regression_test:{node_id}")
            regression_outcomes[node_id] = "missing"
        elif status not in ALLOWED_OUTCOMES:
            invalid_reasons.append(f"unknown_outcome:{node_id}:{status}")
            regression_outcomes[node_id] = status
        else:
            if status in ("skipped", "error"):
                invalid_reasons.append(f"invalid_regression_status:{node_id}:{status}")
            regression_outcomes[node_id] = status

    feature_total = len(fail_to_pass_ids)
    feature_passed = sum(1 for v in feature_outcomes.values() if v == "passed")
    feature_failed = feature_total - feature_passed

    regression_total = len(pass_to_pass_ids)
    regression_passed = sum(1 for v in regression_outcomes.values() if v == "passed")
    regression_failed = regression_total - regression_passed

    valid = len(invalid_reasons) == 0
    if not valid or regression_failed > 0 or feature_total == 0:
        reward = 0.0
    elif feature_passed == feature_total:
        reward = 1.0
    else:
        reward = round(feature_passed / feature_total, 6)

    return ScoreReport(
        reward=reward,
        valid=valid,
        feature_total=feature_total,
        feature_passed=feature_passed,
        feature_failed=feature_failed,
        regression_total=regression_total,
        regression_passed=regression_passed,
        regression_failed=regression_failed,
        invalid_reasons=invalid_reasons,
        feature_outcomes=feature_outcomes,
        regression_outcomes=regression_outcomes,
    )


def score_directory(tests: Path, logs: Path) -> ScoreReport:
    """Score a single verifier invocation and retain its public result files."""
    logs.mkdir(parents=True, exist_ok=True)
    features = load_manifest_ids(tests / "fail_to_pass.json")
    regressions = load_manifest_ids(tests / "pass_to_pass.json")
    xml = logs / "step3-combined.xml"
    if not xml.is_file():
        xml = logs / "pytest-results.xml"
    if xml.is_file():
        observed = parse_junit_outcomes(xml, features + regressions)
        score = compute_reward(features, regressions, *observed)
    else:
        score = compute_reward(features, regressions, {}, suite_errors=["missing_junit"])
    (logs / "outcome-summary.json").write_text(
        json.dumps(score.to_dict(), indent=2) + "\n", encoding="utf-8"
    )
    (logs / "reward.txt").write_text(f"{score.reward}\n", encoding="utf-8")
    return score


if __name__ == "__main__":
    result = score_directory(Path("/tests"), Path("/logs/verifier"))
    print(json.dumps(result.to_dict(), indent=2))
