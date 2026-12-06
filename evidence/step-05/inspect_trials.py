"""Compare each recorded result with the exported package, test manifests and raw JUnit."""

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def junit_key(node):
    head, marker, params = node.partition("[")
    filename, *parts = head.split("::")
    return ".".join([filename[:-3].replace("/", "."), *parts[:-1]]), parts[-1] + marker + params


def inspect(index_path):
    from harbor.models.task.task import Task

    rows = []
    for row in load(index_path)["tasks"]:
        pkg = (index_path.parent / row["package"]).resolve(strict=True)
        digest = hashlib.sha256()
        for path in sorted(pkg.rglob("*"), key=lambda item: item.relative_to(pkg).as_posix()):
            if path.is_file():
                name = path.relative_to(pkg).as_posix().encode()
                digest.update(len(name).to_bytes(8, "big") + name)
                digest.update(hashlib.sha256(path.read_bytes()).digest())
        task = Task(pkg)
        report = {"name": task.name, "package_content_sha256": digest.hexdigest(),
                  "harbor_task_checksum": task.checksum, "trials": {}}
        features = load(pkg / "tests" / "fail_to_pass.json")
        regressions = load(pkg / "tests" / "pass_to_pass.json")
        expected = {junit_key(node): node for node in features + regressions}
        assert len(expected) == len(features) + len(regressions)
        for agent in ("nop", "oracle"):
            result_path = (index_path.parent / row[agent]).resolve(strict=True)
            result = load(result_path)
            verifier = result_path.parent / "verifier"
            score = load(verifier / "outcome-summary.json")
            stdout = (verifier / "test-stdout.txt").read_text(encoding="utf-8", errors="replace")
            assert "IMPORTED_CLICK: /app/src/click/" in stdout
            assert "PYTEST_EXIT_CODE=" + ("1" if agent == "nop" else "0") in stdout
            raw_source = verifier / "step3-combined.xml"
            cases = list(ET.parse(raw_source).iter("testcase"))
            observations = {}
            for case in cases:
                node = expected[(case.attrib["classname"], case.attrib["name"])]
                assert node not in observations
                states = [tag for tag in ("error", "failure", "skipped") if case.find(tag) is not None]
                assert states == (["failure"] if agent == "nop" and node in features else [])
                failure = case.find("failure")
                observation = {"group": "feature" if node in features else "regression",
                               "outcome": "passed" if failure is None else "failed"}
                if failure is not None:
                    observation["message"] = failure.get("message", "")
                    observation["explanation"] = [
                        line.strip() for line in (failure.text or "").splitlines()
                        if "unexpected keyword" in line or "DID NOT RAISE" in line
                    ][-3:]
                observations[node] = observation
            assert set(observations) == set(features + regressions)
            for group, members in (("feature", features), ("regression", regressions)):
                assert score[group + "_outcomes"] == {node: observations[node]["outcome"] for node in members}
            reward = result["verifier_result"]["rewards"]["reward"]
            assert reward == score["reward"] == float((verifier / "reward.txt").read_text()) == (agent == "oracle")
            assert score["valid"] and not score["invalid_reasons"]
            assert result["task_checksum"] == task.checksum and result["task_name"] == task.name
            assert result["agent_info"]["name"] == agent and result["finished_at"]
            assert not result.get("exception_info") and not any(step.get("exception_info") for step in result.get("step_results") or [])
            report["trials"][agent] = {"id": result["id"], "result": row[agent],
                                      "junit_sha256": hashlib.sha256(raw_source.read_bytes()).hexdigest(),
                                      "reward": reward, "observations": observations}
        rows.append(report)
    assert len(rows) == len({row["name"] for row in rows}) == len({row["harbor_task_checksum"] for row in rows}) == 5
    assert len({trial["id"] for row in rows for trial in row["trials"].values()}) == 10
    return rows


if __name__ == "__main__":
    records = inspect(Path(sys.argv[1]).resolve())
    Path(sys.argv[2]).write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    for row in records:
        print(row["name"], row["package_content_sha256"], row["harbor_task_checksum"],
              *(f"{a}={t['reward']} ({t['id']})" for a, t in row["trials"].items()))
