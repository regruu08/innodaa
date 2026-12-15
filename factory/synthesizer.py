"""Worktree-based feature synthesizer for Click 8.5.1 Harbor tasks."""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from factory.composer import RECIPES
from factory.families import (
    FAMILY_DEFINITIONS,
    apply_family_to_worktree,
    build_blueprint_for_family,
    render_family_instruction,
    render_family_tests,
)
from factory.model_client import GeneratorBackend
from factory.scorer import compute_reward, parse_junit_outcomes
from factory.specs import FeatureBlueprint, RepoContext, SynthesizedTask


def _run_cmd(cmd: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a subprocess in cwd with UTF-8 output capture."""
    return subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=check,
    )


def select_portfolio(
    repo_ctx: RepoContext,
    count: int,
    backend: GeneratorBackend,
) -> list[FeatureBlueprint]:
    """Select up to `count` distinct, novelty-verified feature blueprints."""
    if count < 1 or count > len(FAMILY_DEFINITIONS):
        raise ValueError(
            f"Requested count={count} exceeds available verified dimensions ({len(FAMILY_DEFINITIONS)})."
        )

    selected: list[FeatureBlueprint] = []
    seen_ids: set[str] = set()
    seen_dimensions: set[str] = set()

    for family in FAMILY_DEFINITIONS:
        if len(selected) >= count:
            break
        if family.task_id in seen_ids or family.dimension in seen_dimensions:
            continue
        bp = build_blueprint_for_family(family, repo_ctx, backend)
        selected.append(bp)
        seen_ids.add(bp.task_id)
        seen_dimensions.add(bp.dimension)

    if len(selected) != count:
        raise RuntimeError(
            f"Could only build {len(selected)}/{count} distinct novel feature blueprints."
        )
    return selected


def pytest_environment(worktree: Path) -> dict[str, str]:
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "HF_TOKEN", "PYTEST_ADDOPTS"):
        env.pop(key, None)
    env["PYTEST_ADDOPTS"] = "-p no:cacheprovider"
    env["PYTHONPATH"] = str(worktree / "src")
    return env


def _check_worktree(
    python: Path,
    directory: Path,
    xml: Path,
    features: list[str],
    regressions: list[str],
    *,
    patched: bool,
) -> None:
    """Run both sides of the manifest in one invocation and check every outcome."""
    proc = subprocess.run(
        [str(python), "-m", "pytest", f"--junitxml={xml}", *features, *regressions],
        cwd=directory,
        env=pytest_environment(directory),
        timeout=120,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if proc.returncode != int(not patched) or not xml.is_file():
        raise RuntimeError(
            f"{xml.stem} precheck exited {proc.returncode}: {proc.stdout[-1800:]} {proc.stderr[-600:]}"
        )
    observations = parse_junit_outcomes(xml, features + regressions)
    score = compute_reward(features, regressions, *observations)
    if (
        not score.valid
        or score.regression_failed
        or score.feature_passed != (len(features) if patched else 0)
    ):
        raise RuntimeError(f"{xml.stem} test contract failed: {score}")


def synthesize_task(
    repo_ctx: RepoContext,
    blueprint: FeatureBlueprint,
    backend: GeneratorBackend,
    click_python: Path | None = None,
) -> SynthesizedTask:
    """Generate patch, instruction, and tests in a fresh detached Git worktree."""
    if backend.mode not in {"local-ast", "gemini", "openai"}:
        raise ValueError(f"Unsupported backend mode: {backend.mode!r}")
    recipe = RECIPES.get(blueprint.task_id)
    if recipe:
        feature_test_filename, feature_test_code = recipe.filename, recipe.tests()
        instruction_md = recipe.instruction(blueprint, repo_ctx)
    else:
        feature_test_filename, feature_test_code = render_family_tests(blueprint.task_id)
        instruction_md = render_family_instruction(blueprint, repo_ctx)

    tmp_root = Path(tempfile.mkdtemp(prefix=f"innodaa-wt-{blueprint.task_id[:12]}-"))
    worktree_dir = tmp_root / "wt"
    try:
        _run_cmd(
            ["git", "worktree", "add", "--detach", str(worktree_dir), repo_ctx.base_commit],
            cwd=repo_ctx.repo_path,
        )

        tree = ast.parse(feature_test_code, filename=feature_test_filename)
        fail_to_pass_ids = [
            f"tests/{feature_test_filename}::{n.name}"
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
        ]
        mapped = {node for tests in blueprint.requirement_to_tests.values() for node in tests}
        if not fail_to_pass_ids or mapped != set(fail_to_pass_ids):
            raise ValueError(
                f"Test selectors do not match the requirements for {blueprint.task_id}"
            )
        regressions = list(blueprint.regression_targets)
        wt_test_file = worktree_dir / "tests" / feature_test_filename
        if wt_test_file.exists():
            raise ValueError(f"Feature test would overwrite {feature_test_filename}")
        if click_python is not None:
            wt_test_file.write_text(feature_test_code, encoding="utf-8", newline="\n")
            _check_worktree(
                click_python,
                worktree_dir,
                tmp_root / "base.xml",
                fail_to_pass_ids,
                regressions,
                patched=False,
            )

        if recipe:
            recipe.apply(worktree_dir)
        else:
            apply_family_to_worktree(blueprint.task_id, worktree_dir)
        diff_proc = _run_cmd(
            ["git", "diff", "--no-color", "--", *blueprint.target_files], cwd=worktree_dir
        )
        patch_text = diff_proc.stdout.replace("\r\n", "\n")
        if not patch_text.strip():
            raise RuntimeError(f"Generated git diff patch is empty for {blueprint.task_id}")

        if click_python is not None:
            _check_worktree(
                click_python,
                worktree_dir,
                tmp_root / "patched.xml",
                fail_to_pass_ids,
                regressions,
                patched=True,
            )
        return SynthesizedTask(
            blueprint=blueprint,
            instruction_md=instruction_md,
            patch_text=patch_text,
            feature_test_filename=feature_test_filename,
            feature_test_code=feature_test_code,
            fail_to_pass_ids=fail_to_pass_ids,
            pass_to_pass_ids=list(blueprint.regression_targets),
            precheck_base_passed=click_python is not None,
            precheck_patched_passed=click_python is not None,
        )
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree_dir)],
            cwd=repo_ctx.repo_path,
            capture_output=True,
            check=False,
        )
        shutil.rmtree(tmp_root, ignore_errors=True)
