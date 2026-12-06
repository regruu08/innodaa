"""Unit tests for standalone container verifier scoring and JUnit edge cases."""

from __future__ import annotations

import json
from pathlib import Path

from factory.scorer import score_directory


def test_standalone_scorer_uses_exact_pytest_ids(tmp_path: Path) -> None:
    """Verify missing XML, class/parametrized node IDs, and suite error handling."""
    features = ["tests/test_a.py::TestFlags::test_case[x::y]", "tests/test_a.py::test_b"]
    regression = "tests/test_base.py::test_r"
    (tmp_path / "fail_to_pass.json").write_text(json.dumps(features), encoding="utf-8")
    (tmp_path / "pass_to_pass.json").write_text(json.dumps([regression]), encoding="utf-8")

    missing = score_directory(tmp_path, tmp_path)
    assert not missing.valid
    assert missing.reward == 0.0

    xml = tmp_path / "step3-combined.xml"
    cases = (
        '<testcase classname="tests.test_a.TestFlags" name="test_case[x::y]"/>'
        '<testcase classname="tests.test_a" name="test_b"><failure/></testcase>'
        '<testcase classname="tests.test_base" name="test_r"/>'
    )
    xml.write_text("<testsuite>" + cases + "</testsuite>", encoding="utf-8")
    partial = score_directory(tmp_path, tmp_path)
    assert partial.valid
    assert partial.reward == 0.5

    xml.write_text(
        '<testsuite errors="1">'
        + cases
        + '<testcase name="collection"><error/></testcase></testsuite>',
        encoding="utf-8",
    )
    invalid = score_directory(tmp_path, tmp_path)
    assert not invalid.valid
    assert invalid.reward == 0.0
    assert float((tmp_path / "reward.txt").read_text(encoding="utf-8")) == 0.0


def test_standalone_scorer_rejects_unexpected_test_results(tmp_path: Path) -> None:
    """Unexpected testcase outcomes invalidate positive credit."""
    features = ["tests/test_a.py::test_f"]
    regressions = ["tests/test_base.py::test_r"]
    (tmp_path / "fail_to_pass.json").write_text(json.dumps(features), encoding="utf-8")
    (tmp_path / "pass_to_pass.json").write_text(json.dumps(regressions), encoding="utf-8")

    xml = tmp_path / "step3-combined.xml"
    xml.write_text(
        "<testsuite>"
        '<testcase classname="tests.test_a" name="test_f"/>'
        '<testcase classname="tests.test_base" name="test_r"/>'
        '<testcase classname="tests.test_extra" name="test_bonus"/>'
        "</testsuite>",
        encoding="utf-8",
    )
    report = score_directory(tmp_path, tmp_path)
    assert not report.valid
    assert "unexpected_test_results" in report.invalid_reasons
    assert report.reward == 0.0
