"""Build one judge-ready ZIP from a completed five-task factory run."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import runpy
import sys
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "runs/judge-final"
SOURCES = (
    "README.md",
    "TECHNICAL-EXPLANATION.md",
    "pyproject.toml",
    "Dockerfile",
    ".dockerignore",
    ".editorconfig",
    ".env.example",
    ".gitattributes",
    ".gitignore",
    "docs/Participant-Guide.pdf",
    "docs/walkthrough.mp4",
    "app/static/index.html",
    "app/static/style.css",
    "app/static/workbench.js",
    "app/static/assembly.svg",
    "app/static/mark.svg",
)
PACKAGE = (
    "instruction.md",
    "task.toml",
    "solution/feature.patch",
    "solution/solve.sh",
    "environment/Dockerfile",
    "tests/score_results.py",
    "tests/test.sh",
    "tests/fail_to_pass.json",
    "tests/pass_to_pass.json",
)
JOB = ("config.json", "job.log", "lock.json", "result.json")
TRIAL = (
    "config.json",
    "lock.json",
    "result.json",
    "trial.log",
    "artifacts/manifest.json",
    "verifier/outcome-summary.json",
    "verifier/pytest-output.log",
    "verifier/reward.txt",
    "verifier/selected-nodes.txt",
    "verifier/step3-combined.xml",
    "verifier/test-stdout.txt",
)


def _read(root: Path, relative: str) -> bytes:
    path = root / relative
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"Expected a regular file without links: {relative}")
    return path.read_bytes()


def _batch_files(batch: Path) -> dict[str, bytes]:
    """Use the index to select just the two scored trials for each known family."""
    from factory.families import FAMILY_DEFINITIONS
    from factory.specs import BASE_COMMIT

    files = {name: _read(batch, name) for name in ("batch-index.json", "run_manifest.json")}
    rows = json.loads(files["batch-index.json"])["tasks"]
    manifest = json.loads(files["run_manifest.json"])
    if (
        len(rows) != 5
        or len(manifest["tasks"]) != 5
        or manifest["accepted_count"] != 5
        or manifest["requested_count"] != 5
        or manifest["base_commit"] != BASE_COMMIT
    ):
        raise ValueError("Expected five accepted tasks from the pinned Click revision")

    families = {f.task_id: f.test_filename for f in FAMILY_DEFINITIONS}
    for i, (row, record) in enumerate(zip(rows, manifest["tasks"], strict=True), 1):
        attempt = record["attempt"]
        task = attempt["task_id"]
        if (
            task not in families
            or row["package"] != f"packages/{task}"
            or attempt["status"] != "ACCEPTED"
        ):
            raise ValueError(f"Invalid package or status for attempt {i}")
        name = f"attempts/attempt-{i:03d}-{task}/attempt.json"
        files[name] = _read(batch, name)
        if json.loads(files[name]) != record:
            raise ValueError(f"Attempt disagrees with run manifest for {task}")
        for filename in (*PACKAGE, f"tests/{families[task]}"):
            name = f"packages/{task}/{filename}"
            files[name] = _read(batch, name)

        for role in ("nop", "oracle"):
            path = row[role]
            pattern = rf"harbor/{re.escape(task)}/{role}/[0-9_-]+/{re.escape(task)}__[a-zA-Z0-9_-]+/result\.json"
            if not re.fullmatch(pattern, path):
                raise ValueError(f"Expected a relative Harbor result path for {task}/{role}")
            trial = path.rsplit("/", 1)[0]
            job = trial.rsplit("/", 1)[0]
            for filename in JOB:
                name = f"{job}/{filename}"
                files[name] = _read(batch, name)
            for filename in TRIAL + (("agent/oracle.txt",) if role == "oracle" else ()):
                name = f"{trial}/{filename}"
                files[name] = _read(batch, name)
            summary = json.loads(files[f"{trial}/verifier/outcome-summary.json"])
            if record[role]["returncode"] != 0 or record[role]["outcome_summary"] != summary:
                raise ValueError(f"Inconsistent trial summary for {task}/{role}")
    return {f"{OUTPUT}/{name}": data for name, data in files.items()}


def _source_files() -> dict[str, bytes]:
    names = list(SOURCES)
    for pattern in ("factory/*.py", "app/*.py", "tests/test_*.py", "tools/*.py"):
        names.extend(path.relative_to(ROOT).as_posix() for path in ROOT.glob(pattern))
    for name in ("docs/TRACK1.md", "docs/track1-results.json"):
        if (ROOT / name).is_file():
            names.append(name)
    for role in ("nop", "oracle"):
        names.extend(
            path.relative_to(ROOT).as_posix()
            for path in ROOT.glob(f"docs/trials/click-*/{role}.xml")
        )
    files = {name: _read(ROOT, name) for name in names}
    # Repository notes describe the earlier sample batch. Keep historical links
    # resolvable without copying those older trials into the submission.
    historical = (
        "https://github.com/regruu08/innodaa/blob/d61c92f1b1f4f07a800d421dc85476fa94d8c9c0/"
    )
    for name in ("README.md", "TECHNICAL-EXPLANATION.md"):
        text = files[name].decode("utf-8")
        text = re.sub(
            r"\]\(((?:evidence/|runs/step03-|runs/judge-final/harbor/|\.github/|docs/(?:AUDIT|VERIFICATION-REPORT|PROJECT_CONTEXT|UPGRADE|validation)\.)[^)]*)\)",
            lambda m: f"]({historical}{m[1]})",
            text,
        )
        files[name] = (
            "> See [SUBMISSION.md](SUBMISSION.md) for this run. Earlier validation records are historical.\n\n"
            + text
        ).encode()
    return files


def _verify(data: bytes, files: dict[str, bytes]) -> None:
    """Verify the actual ZIP payload, including every raw byte and both agent roles."""
    from factory.harbor_runner import check_static_package, harbor_checksum
    from factory.specs import BASE_COMMIT

    with zipfile.ZipFile(BytesIO(data)) as archive, TemporaryDirectory() as temp:
        if sorted(archive.namelist()) != sorted(files):
            raise ValueError("Unexpected ZIP entries")
        for name, original in files.items():
            content = archive.read(name)
            if content != original:
                raise ValueError(f"ZIP differs from source for {name}")
            if name.startswith(OUTPUT + "/"):
                target = Path(temp) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        batch = Path(temp) / OUTPUT
        # Reuse the standalone checker with the core's Harbor-compatible identity
        # implementation, so packaging needs no additional dependencies.
        audit = runpy.run_path(str(ROOT / "tools/check_batch.py"))["audit"]
        audit(batch / "batch-index.json", identity=lambda p: (p.name, harbor_checksum(p)))
        for record in json.loads(files[f"{OUTPUT}/run_manifest.json"])["tasks"]:
            task = record["attempt"]["task_id"]
            static = check_static_package(batch / "packages" / task, BASE_COMMIT)
            if (
                static != record["static_check"]
                or static["content_sha256"] != record["attempt"]["content_sha256"]
            ):
                raise ValueError(f"Package differs from run manifest for {task}")


def _submission_note(files: dict[str, bytes]) -> bytes:
    note = """# Click Factory | Track 1

Start with the [setup instructions](README.md), [technical explanation](TECHNICAL-EXPLANATION.md)
and [walkthrough](docs/walkthrough.mp4). This ZIP contains one five-task batch.

The [batch index](runs/judge-final/batch-index.json) links every task to its original
baseline and oracle trials. The [run manifest](runs/judge-final/run_manifest.json)
records the input revision, upstream revision, package hashes and generation decisions.
Use a Python environment with Harbor 0.25.0 to verify the included evidence.

```sh
python tools/check_batch.py runs/judge-final/batch-index.json
```

The raw logs and JSON retain historical host paths and trial identifiers for provenance.
Use the relative index paths on your own machine. Earlier reports in the project
documentation refer to prior runs and are linked separately.

## Included packages and raw trials

| Task requirements | Baseline reward | Oracle reward |
|---|---:|---:|
"""
    for row in json.loads(files[f"{OUTPUT}/batch-index.json"])["tasks"]:
        task = Path(row["package"]).name
        note += (
            f"| [{task}]({OUTPUT}/{row['package']}/instruction.md) "
            f"| [0.0]({OUTPUT}/{row['nop']}) | [1.0]({OUTPUT}/{row['oracle']}) |\n"
        )
    if "docs/TRACK1.md" in files:
        note += "\nRead the [Track 1 evaluation guide](docs/TRACK1.md).\n"
    return note.encode()


def build(batch: Path, destination: Path) -> str:
    """Create a verified archive without changing the selected batch or replacing an existing ZIP."""
    batch = batch.resolve(strict=True)
    if destination.resolve().is_relative_to(batch):
        raise ValueError("Choose an output path outside the selected batch")
    if destination.exists():
        raise FileExistsError(f"Choose a new ZIP file instead of {destination}")
    files = _batch_files(batch)
    files.update(_source_files())
    files["SUBMISSION.md"] = _submission_note(files)
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, content in sorted(files.items()):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
    data = stream.getvalue()
    _verify(data, files)
    with destination.open("xb") as handle:
        handle.write(data)
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path, help="Directory containing batch-index.json")
    parser.add_argument("destination", type=Path, help="New ZIP file outside the batch")
    args = parser.parse_args()
    try:
        digest = build(args.batch, args.destination)
    except (OSError, ValueError, KeyError, TypeError, ParseError, zipfile.BadZipFile) as exc:
        sys.exit(f"Submission check failed: {exc}")
    print(f"Verified 5 packages and 10 trials in {args.destination} (SHA-256 {digest})")
