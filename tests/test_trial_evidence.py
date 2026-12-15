"""Recalculate both recorded batches from their original container JUnit files."""

import hashlib
import json
from pathlib import Path

from factory.scorer import compute_reward, parse_junit_outcomes
from factory.specs import BASE_COMMIT


def test_track1_evidence() -> None:
    docs = Path(__file__).resolve().parents[1] / "docs"
    report = json.loads((docs / "track1-results.json").read_bytes())
    assert report["base_commit"] == BASE_COMMIT
    assert set(report["docker"]) == {"portfolio", "compose"}
    seen = set()
    for batch in report["docker"].values():
        assert len(batch["tasks"]) == 5
        for task, record in batch["tasks"].items():
            assert task not in seen
            seen.add(task)
            features = list(record["nop"]["feature_outcomes"])
            regressions = list(record["nop"]["regression_outcomes"])
            assert features and regressions
            for role, reward in [("nop", 0.0), ("oracle", 1.0)]:
                xml = docs / "trials" / task / f"{role}.xml"
                row = record[role]
                assert hashlib.sha256(xml.read_bytes()).hexdigest() == row["junit_sha256"]
                result = compute_reward(
                    features, regressions, *parse_junit_outcomes(xml, features + regressions)
                )
                assert result.valid and result.reward == reward
                assert all(row[k] == v for k, v in result.to_dict().items())
