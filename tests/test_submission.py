"""Submission packaging checks using the real, archived Harbor fixtures."""

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import pytest

from tools.build_submission import OUTPUT, ROOT, build


def test_submission_preserves_one_batch_and_omits_unrelated_files(tmp_path: Path) -> None:
    source = ROOT / OUTPUT
    batch = shutil.copytree(source, tmp_path / "completed")
    (batch / "other.log").write_text("out of scope")
    (batch / "packages/other-task").mkdir()
    (batch / "packages/other-task/task.toml").write_text("unrelated")
    destination = tmp_path / "submission.zip"
    digest = build(batch, destination)
    assert digest == hashlib.sha256(destination.read_bytes()).hexdigest()
    with zipfile.ZipFile(destination) as archive:
        entries = set(archive.namelist())
        assert {
            "SUBMISSION.md",
            "README.md",
            "TECHNICAL-EXPLANATION.md",
            "docs/walkthrough.mp4",
            "factory/cli.py",
            "app/static/index.html",
            "Dockerfile",
            "tools/check_batch.py",
        } <= entries
        assert b"historical host paths" in archive.read("SUBMISSION.md")
        assert not any(name.startswith(("evidence/", "tmp/", ".venvs/")) for name in entries)
        assert not any("__pycache__" in name for name in entries)
        expected = {
            p.relative_to(ROOT).as_posix()
            for p in source.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        assert {name for name in entries if name.startswith("runs/")} == expected
        assert sum(name.endswith("/task.toml") for name in expected) == 5
        assert sum(name.endswith("/step3-combined.xml") for name in expected) == 10
        for name in expected:
            assert archive.read(name) == (ROOT / name).read_bytes()
            if name.endswith(".sh"):
                assert archive.getinfo(name).external_attr >> 16 & 0o111


def test_rejects_changed_reference_and_never_writes_invalid_zip(tmp_path: Path) -> None:
    batch = shutil.copytree(ROOT / OUTPUT, tmp_path / "batch")
    patch = next(batch.glob("packages/*/solution/feature.patch"))
    patch.write_text("different content")
    destination = tmp_path / "invalid.zip"
    with pytest.raises(ValueError, match="does not match exported task"):
        build(batch, destination)
    assert not destination.exists()


def test_submission_rejects_an_index_outside_its_batch(tmp_path: Path) -> None:
    source = ROOT / OUTPUT
    index = json.loads((source / "batch-index.json").read_bytes())
    index["tasks"][0]["nop"] = "../unrelated/result.json"
    batch = shutil.copytree(source, tmp_path / "batch")
    (batch / "batch-index.json").write_text(json.dumps(index))
    with pytest.raises(ValueError, match="relative Harbor result path"):
        build(batch, tmp_path / "submission.zip")


def test_submission_requires_a_completed_five_task_manifest(tmp_path: Path) -> None:
    batch = tmp_path / "incomplete"
    batch.mkdir()
    shutil.copyfile(ROOT / OUTPUT / "batch-index.json", batch / "batch-index.json")
    manifest = json.loads((ROOT / OUTPUT / "run_manifest.json").read_bytes())
    manifest["accepted_count"] = 4
    (batch / "run_manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="five accepted"):
        build(batch, tmp_path / "submission.zip")
