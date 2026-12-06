"""Inspect the static Linux Harbor package for the Innodata Click pilot."""

import argparse
import hashlib
import json
import sys
import tomllib
from pathlib import Path

BASE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def test_ids(folder, name):
    values = json.loads((folder / "tests" / name).read_text(encoding="utf-8"))
    if not isinstance(values, list) or not values:
        raise ValueError(f"{name}: expected a nonempty JSON array of pytest node IDs")
    if any(not isinstance(v, str) or not v.strip() or v != v.strip() for v in values):
        raise ValueError(f"{name}: expected nonblank, trimmed strings")
    if len(set(values)) != len(values):
        raise ValueError(f"{name}: duplicate ID")
    return set(values)


def inspect(folder):
    for rel in (
        "instruction.md",
        "task.toml",
        "environment/Dockerfile",
        "solution/solve.sh",
        "tests/test.sh",
    ):
        data = (folder / rel).read_bytes()
        if not data.strip():
            raise ValueError(f"{rel}: empty file")
        if rel.endswith(".sh") and b"\r\n" in data:
            raise ValueError(f"{rel}: use LF for the Linux runner")
    with (folder / "task.toml").open("rb") as stream:
        config = tomllib.load(stream)
    # Accept either organizer metadata placement. Harbor validates its schema at runtime.
    metadata = config.get("metadata", {})
    pins = [
        section["base_commit"]
        for section in (config, metadata)
        if isinstance(section, dict) and "base_commit" in section
    ]
    if not pins or any(pin != BASE for pin in pins):
        raise ValueError("task.toml: missing or inconsistent pinned base_commit")
    features = test_ids(folder, "fail_to_pass.json")
    regressions = test_ids(folder, "pass_to_pass.json")
    if features & regressions:
        raise ValueError("A pytest ID appears in both manifests")

    # Hash relative paths and bytes with length framing, independent of output folder.
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
        if path.is_symlink():
            raise ValueError(
                f"Digest helper cannot certify symlink {path}; inspect its target separately"
            )
        if path.is_file():
            name = path.relative_to(folder).as_posix().encode()
            digest.update(len(name).to_bytes(8, "big") + name)
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return {
        "content_sha256": digest.hexdigest(),
        "feature_ids": len(features),
        "regression_ids": len(regressions),
        "check": "static layout and manifests",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.task), indent=2))
    except (OSError, ValueError) as exc:
        sys.exit(f"Package check: {exc}")
