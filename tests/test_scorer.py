"""Unit tests for the factory scorer and static package checks."""

from __future__ import annotations

from pathlib import Path

from factory.scorer import compute_reward, parse_junit_outcomes


def test_scorer_four_synthetic_outcome_sets() -> None:
    """Exercise the four required synthetic reward cases."""
    f_ids = ["tests/test_f.py::test_a", "tests/test_f.py::test_b"]
    p_ids = [
        "tests/test_options.py::test_multiple_required",
        "tests/test_options.py::test_missing_required_flag",
    ]

    # Case 1: 0/2 features with all regressions green -> 0.0
    r0 = compute_reward(
        f_ids,
        p_ids,
        {
            f_ids[0]: "failed",
            f_ids[1]: "failed",
            p_ids[0]: "passed",
            p_ids[1]: "passed",
        },
    )
    assert r0.valid is True
    assert r0.reward == 0.0

    # Case 2: 1/2 features with all regressions green -> 0.5
    r1 = compute_reward(
        f_ids,
        p_ids,
        {
            f_ids[0]: "passed",
            f_ids[1]: "failed",
            p_ids[0]: "passed",
            p_ids[1]: "passed",
        },
    )
    assert r1.valid is True
    assert r1.reward == 0.5

    # Case 3: 2/2 features with all regressions green -> 1.0
    r2 = compute_reward(
        f_ids,
        p_ids,
        {
            f_ids[0]: "passed",
            f_ids[1]: "passed",
            p_ids[0]: "passed",
            p_ids[1]: "passed",
        },
    )
    assert r2.valid is True
    assert r2.reward == 1.0

    # Case 4: 2/2 features with one regression failure -> 0.0
    r3 = compute_reward(
        f_ids,
        p_ids,
        {
            f_ids[0]: "passed",
            f_ids[1]: "passed",
            p_ids[0]: "passed",
            p_ids[1]: "failed",
        },
    )
    assert r3.valid is True
    assert r3.reward == 0.0


def test_scorer_rejects_missing_or_skipped_or_duplicate(tmp_path: Path) -> None:
    """Ensure missing, skipped, or duplicate tests invalidate the score."""
    f_ids = ["tests/test_f.py::test_a"]
    p_ids = ["tests/test_options.py::test_multiple_required"]

    missing = compute_reward(f_ids, p_ids, {f_ids[0]: "passed"})
    assert missing.valid is False
    assert missing.reward == 0.0

    skipped = compute_reward(f_ids, p_ids, {f_ids[0]: "skipped", p_ids[0]: "passed"})
    assert skipped.valid is False
    assert skipped.reward == 0.0

    dup = compute_reward(
        f_ids,
        p_ids,
        {f_ids[0]: "passed", p_ids[0]: "passed"},
        duplicate_ids=[f_ids[0]],
    )
    assert dup.valid is False
    assert dup.reward == 0.0

    xml_path = tmp_path / "junit.xml"
    xml_path.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="2" errors="0" failures="0" skipped="0">
    <testcase classname="tests.test_f" name="test_a" file="tests/test_f.py" time="0.01"/>
    <testcase classname="tests.test_options" name="test_multiple_required" file="tests/test_options.py" time="0.01"/>
  </testsuite>
</testsuites>
""",
        encoding="utf-8",
    )
    outcomes, dups, errs = parse_junit_outcomes(xml_path)
    assert dups == []
    assert errs == []
    parsed_score = compute_reward(f_ids, p_ids, outcomes)
    assert parsed_score.valid is True
    assert parsed_score.reward == 1.0


def test_junit_identity_cannot_be_replaced_by_file_attribute(tmp_path: Path) -> None:
    report = tmp_path / "replaced.xml"
    report.write_text(
        '<testsuite><testcase classname="tests.unrelated" file="tests/test_a.py" name="test_x"/></testsuite>'
    )
    _, _, errors = parse_junit_outcomes(report, ["tests/test_a.py::test_x"])
    assert errors
