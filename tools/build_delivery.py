"""Rebuild the submission archive from the cleaned repository layout."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "README.md",
    "TECHNICAL-EXPLANATION.md",
    "STEP-05-AUDIT-REPORT.md",
    "factory",
    "tests",
    "tools",
    "docs",
    "pyproject.toml",
    ".editorconfig",
    ".gitattributes",
    ".gitignore",
    ".env.example",
    ".github",
    "step-05",
    "evidence",
    "runs/step02-pilot-20261205-2056",
    "runs/step03-batch-20261205-2210",
    "runs/judge-original",
    "runs/judge-final",
)
OPTIONAL_SOURCES = (
    "Innodata-Track1-Antigravity-Kit/track1-kit/BUILD-CHECKLIST.md",
    "runs/step03-batch-20261205-2147",
    "runs/step03-batch-20261205-2150",
    "runs/step03-batch-20261205-2152",
    "runs/step03-batch-20261205-2201",
)


def build(destination: Path) -> None:
    """Create a normalized ZIP archive outside the repository root."""
    if destination.is_relative_to(ROOT):
        raise ValueError("Choose a new ZIP path outside the project")
    paths: list[Path] = []
    targets = list(SOURCES) + [name for name in OPTIONAL_SOURCES if (ROOT / name).exists()]
    for name in targets:
        path = (ROOT / name).resolve(strict=True)
        for item in path.rglob("*") if path.is_dir() else [path]:
            if item.is_symlink():
                raise ValueError(f"Unexpected symlink: {item}")
            if item.is_file() and not {"__pycache__", ".pytest_cache"}.intersection(item.parts):
                paths.append(item)
    for run in ("judge-original", "judge-final"):
        index = ROOT / "runs" / run / "batch-index.json"
        if len(json.loads(index.read_text(encoding="utf-8-sig"))["tasks"]) != 5:
            raise ValueError(f"Incomplete batch: {index}")
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(paths, key=lambda p: p.relative_to(ROOT).as_posix()):
            entry = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2026, 12, 6, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if path.suffix == ".sh" else 0o100644) << 16
            archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    print(f"{len(paths)} files; SHA-256 {hashlib.sha256(destination.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    build(parser.parse_args().zip.resolve())
