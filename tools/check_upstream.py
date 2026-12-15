"""Check all generated feature selectors against a trusted Click origin/main snapshot."""

from __future__ import annotations

import argparse
import ast
import io
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory.composer import RECIPES
from factory.families import FAMILY_DEFINITIONS, render_family_tests
from factory.repo_inspector import inspect_repository
from factory.scorer import parse_junit_outcomes
from factory.specs import BASE_COMMIT
from factory.synthesizer import pytest_environment


def check(repo: Path, python: Path, output: Path) -> bool:
    context = inspect_repository(repo, BASE_COMMIT)
    revision = context.upstream_head
    if not revision or not context.clean_status:
        raise ValueError("Use a clean pinned checkout with origin/main")
    output.mkdir(parents=True, exist_ok=False)
    xml = (output / "upstream.xml").resolve()
    with tempfile.TemporaryDirectory(prefix="click-upstream-") as temp:
        root = Path(temp)
        git = shutil.which("git")
        if not git:
            raise RuntimeError("Git is required")
        archive = subprocess.run(  # noqa: S603
            [git, "archive", "--format=zip", revision, "src/click"],
            cwd=repo,
            check=True,
            capture_output=True,
        ).stdout
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            bundle.extractall(root)
        (root / "tests").mkdir()
        tests = {f.task_id: render_family_tests(f.task_id) for f in FAMILY_DEFINITIONS}
        tests.update({r.task_id: (r.filename, r.tests()) for r in RECIPES.values()})
        groups = {}
        for task, (name, code) in tests.items():
            (root / "tests" / name).write_text(code, encoding="utf-8", newline="\n")
            groups[task] = [
                f"tests/{name}::{n.name}"
                for n in ast.parse(code).body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
            ]
        selectors = [node for group in groups.values() for node in group]
        # Avoid silently exercising an editable installation from the pinned checkout.
        run = subprocess.run(  # noqa: S603
            [
                str(python.absolute()),
                "-c",
                "from pathlib import Path; import click,pytest,sys; "
                'assert Path(click.__file__).resolve().parent == Path("src/click").resolve(); '
                "sys.exit(pytest.main(sys.argv[1:]))",
                "-q",
                "--tb=short",
                f"--junitxml={xml}",
                "tests",
            ],
            cwd=root,
            env=pytest_environment(root),
            timeout=180,
            capture_output=True,
        )
        (output / "pytest.log").write_bytes(run.stdout + run.stderr)
        if run.returncode not in (0, 1) or not xml.is_file():
            raise RuntimeError("Upstream probe could not run. See pytest.log.")
        results, duplicates, errors = parse_junit_outcomes(xml, selectors)
        if (
            duplicates
            or errors
            or set(results) != set(selectors)
            or any(s not in {"passed", "failed"} for s in results.values())
        ):
            raise RuntimeError("Invalid upstream test execution. See upstream.xml.")
        passed = [node for node in selectors if results[node] == "passed"]
        summary = {
            "upstream": revision,
            "features": len(selectors),
            "unexpected_passes": passed,
            "failed_per_task": {
                name: sum(results[n] == "failed" for n in ids) for name, ids in groups.items()
            },
        }
        (output / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        print(
            f"{len(groups)} tasks, {len(selectors)} selectors, {len(passed)} upstream passes on {revision}"
        )
        return not passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.exit(0 if check(args.repo, args.python, args.out) else 1)
