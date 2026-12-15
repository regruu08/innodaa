"""Cross-check five exported tasks against Harbor 0.25.x and raw pytest JUnit XML."""

import argparse
import json
import sys
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def within(folder, relative):
    path = (folder / relative).resolve(strict=True)
    require(path.is_relative_to(folder.resolve()), "Index path outside batch directory")
    return path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_ids(package, name):
    ids = read_json(package / "tests" / name)
    require(isinstance(ids, list) and ids, f"Empty or malformed {name}")
    require(all(isinstance(i, str) and "::" in i for i in ids), f"Bad node ID in {name}")
    require(len(ids) == len(set(ids)), f"Duplicate pytest ID in {name}")
    return set(ids)


def junit_key(nodeid):
    # pytest's standard JUnit mapping preserves parameter text including '::'.
    head, bracket, parameter = nodeid.partition("[")
    path, *names = head.split("::")
    require(path.endswith(".py") and names, f"Unsupported pytest ID {nodeid}")
    classname = ".".join([path[:-3].replace("/", "."), *names[:-1]])
    return classname, names[-1] + bracket + parameter


def check_xml(trial_dir, features, regressions, agent):
    expected = {junit_key(i): i for i in features | regressions}
    require(len(expected) == len(features) + len(regressions), "Ambiguous JUnit identifiers")
    reports = sorted((trial_dir / "verifier").glob("step3-*.xml"))
    require(reports, "Missing verifier/step3-*.xml from the scored pytest invocation(s)")
    found = set()
    for report in reports:
        root = ET.parse(report).getroot()
        require(root.tag in {"testsuite", "testsuites"}, f"Invalid JUnit root in {report}")
        require(
            all(int(s.get("errors", "0")) == 0 for s in root.iter("testsuite")),
            "JUnit suite errors",
        )
        for case in root.iter("testcase"):
            key = (case.get("classname"), case.get("name"))
            require(key in expected, f"Unexpected or uncollected test {key} in {report}")
            nodeid = expected[key]
            require(nodeid not in found, f"Duplicated test result {nodeid}")
            found.add(nodeid)
            require(
                case.find("error") is None and case.find("skipped") is None,
                f"{nodeid} errored or skipped in {report}",
            )
            failure = case.find("failure")
            should_fail = agent == "nop" and nodeid in features
            require((failure is not None) == should_fail, f"Unexpected outcome for {nodeid}")
            if should_fail:
                require(
                    (failure.get("message") or failure.text or "").strip(),
                    f"Missing failure detail for {nodeid}",
                )
    require(
        found == features | regressions,
        f"Missing tests: {sorted((features | regressions) - found)}",
    )


def harbor_identity(package):
    from harbor.models.task.task import Task

    task = Task(package)
    return task.name, task.checksum


def audit(index_path, identity=harbor_identity):
    index = read_json(index_path)
    rows = index["tasks"]
    require(isinstance(rows, list) and len(rows) == 5, "Expected five task rows")
    seen_trials, seen_packages, seen_names, seen_hashes = set(), set(), set(), set()
    counts = []
    for row in rows:
        package = within(index_path.parent, row["package"])
        name, checksum = identity(package)
        require(
            package not in seen_packages and name not in seen_names and checksum not in seen_hashes,
            f"Duplicate package, name or content: {package}",
        )
        seen_packages.add(package)
        seen_names.add(name)
        seen_hashes.add(checksum)
        with (package / "task.toml").open("rb") as stream:
            config = tomllib.load(stream)
        pins = [
            c["base_commit"] for c in (config, config.get("metadata", {})) if "base_commit" in c
        ]
        require(pins and all(p == PIN for p in pins), f"Wrong or missing base commit: {name}")
        features = read_ids(package, "fail_to_pass.json")
        regressions = read_ids(package, "pass_to_pass.json")
        require(not features & regressions, f"Overlapping manifests: {name}")
        for agent, expected_reward in (("nop", 0), ("oracle", 1)):
            path = within(index_path.parent, row[agent])
            trial = read_json(path)
            label = f"{name}/{agent}: {path}"
            require(
                path.name == "result.json" and trial.get("finished_at"),
                f"Incomplete trial: {label}",
            )
            require(
                trial["id"] and trial["id"] not in seen_trials,
                f"Duplicate or missing trial ID: {label}",
            )
            seen_trials.add(trial["id"])
            require(
                trial["task_name"] == name and trial["task_checksum"] == checksum,
                f"Result does not match exported task: {label}",
            )
            require(
                trial["agent_info"]["name"] == agent and not trial.get("exception_info"),
                f"Wrong agent or trial exception: {label}",
            )
            require(
                not any(s.get("exception_info") for s in (trial.get("step_results") or [])),
                f"Step exception: {label}",
            )
            reward = (trial.get("verifier_result") or {}).get("rewards") or {}
            value = reward.get("reward")
            require(
                type(value) in (int, float) and value == expected_reward, f"Wrong reward: {label}"
            )
            recorded = float(within(path.parent, "verifier/reward.txt").read_text())
            require(recorded == value, f"Reward file mismatch: {label}")
            check_xml(path.parent, features, regressions, agent)
        counts.append((name, len(features), len(regressions)))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="Batch JSON index; paths relative to this file")
    args = parser.parse_args()
    try:
        for name, nfeature, nreg in audit(args.index.resolve()):
            print(f"{name}: {nfeature} feature IDs, {nreg} regression IDs, nop=0, oracle=1")
        print("Verified 5 package identities and 10 trial results against the test manifests.")
    except (
        OSError,
        ImportError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        ET.ParseError,
    ) as exc:
        sys.exit(f"Batch evidence check failed: {exc}")
