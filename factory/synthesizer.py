"""Worktree-based feature synthesizer for Click 8.5.1 Harbor tasks."""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from factory.families import (
    FAMILY_DEFINITIONS,
    apply_family_to_worktree,
    build_blueprint_for_family,
    render_family_instruction,
    render_family_tests,
)
from factory.model_client import GeneratorBackend
from factory.scorer import parse_junit_outcomes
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
    env["PYTHONPATH"] = str(worktree / "src")
    return env


def synthesize_task(
    repo_ctx: RepoContext,
    blueprint: FeatureBlueprint,
    backend: GeneratorBackend,
    click_python: Path | None = None,
) -> SynthesizedTask:
    """Generate patch, instruction, and tests in a fresh detached Git worktree."""
    if backend.mode not in {"local-ast", "gemini", "openai"}:
        raise ValueError(f"Unsupported backend mode: {backend.mode!r}")
    feature_test_filename, feature_test_code = render_family_tests(blueprint.task_id)
    instruction_md = render_family_instruction(blueprint, repo_ctx)

    tmp_root = Path(tempfile.mkdtemp(prefix=f"innodaa-wt-{blueprint.task_id[:12]}-"))
    worktree_dir = tmp_root / "wt"
    try:
        _run_cmd(
            ["git", "worktree", "add", "--detach", str(worktree_dir), repo_ctx.base_commit],
            cwd=repo_ctx.repo_path,
        )

        precheck_base_passed = False
        precheck_patched_passed = False
        warnings: list[str] = []

        wt_test_file = worktree_dir / "tests" / feature_test_filename
        wt_test_file.write_text(feature_test_code, encoding="utf-8", newline="\n")

        if click_python and click_python.exists():
            wt_env = pytest_environment(worktree_dir)

            base_collect = subprocess.run(
                [
                    str(click_python),
                    "-m",
                    "pytest",
                    f"tests/{feature_test_filename}",
                    "--collect-only",
                    "-q",
                ],
                cwd=worktree_dir,
                env=wt_env,
                timeout=120,
                text=True,
                capture_output=True,
                check=False,
            )
            if base_collect.returncode != 0:
                raise RuntimeError(
                    f"Feature test collection failed on clean base:\n{base_collect.stdout}\n{base_collect.stderr}"
                )
            junit_base = tmp_root / "base-feat.xml"
            base_feat = subprocess.run(
                [
                    str(click_python),
                    "-m",
                    "pytest",
                    f"tests/{feature_test_filename}",
                    f"--junitxml={junit_base}",
                ],
                cwd=worktree_dir,
                env=wt_env,
                timeout=120,
                text=True,
                capture_output=True,
                check=False,
            )
            base_outcomes, _, base_errs = parse_junit_outcomes(junit_base)
            all_feat_failed = (
                bool(base_outcomes)
                and not base_errs
                and all(st == "failed" for st in base_outcomes.values())
            )
            base_reg = subprocess.run(
                [str(click_python), "-m", "pytest", *blueprint.regression_targets],
                cwd=worktree_dir,
                env=wt_env,
                timeout=120,
                text=True,
                capture_output=True,
                check=False,
            )
            precheck_base_passed = (
                base_feat.returncode == 1 and all_feat_failed and base_reg.returncode == 0
            )
            if not precheck_base_passed:
                raise RuntimeError(
                    f"Clean base precheck failed for {blueprint.task_id} "
                    f"(feat_rc={base_feat.returncode}, all_feat_failed={all_feat_failed}, "
                    f"outcomes={base_outcomes}, reg_rc={base_reg.returncode}).\n"
                    f"{base_feat.stdout}\n{base_reg.stdout}"
                )

        wt_test_file.unlink()
        apply_family_to_worktree(blueprint.task_id, worktree_dir)

        diff_proc = _run_cmd(["git", "diff", "--no-color"], cwd=worktree_dir)
        patch_text = diff_proc.stdout.replace("\r\n", "\n")
        if not patch_text.strip():
            raise RuntimeError(f"Generated git diff patch is empty for {blueprint.task_id}")

        wt_test_file.write_text(feature_test_code, encoding="utf-8", newline="\n")
        if click_python and click_python.exists():
            wt_env = pytest_environment(worktree_dir)
            patched_run = subprocess.run(
                [
                    str(click_python),
                    "-m",
                    "pytest",
                    f"tests/{feature_test_filename}",
                    *blueprint.regression_targets,
                ],
                cwd=worktree_dir,
                env=wt_env,
                timeout=120,
                text=True,
                capture_output=True,
                check=False,
            )
            precheck_patched_passed = patched_run.returncode == 0
            if not precheck_patched_passed:
                raise RuntimeError(
                    f"Patched worktree pytest failed for {blueprint.task_id}:\n"
                    f"{patched_run.stdout}\n{patched_run.stderr}"
                )

        tree = ast.parse(feature_test_code, filename=feature_test_filename)
        fail_to_pass_ids = [
            f"tests/{feature_test_filename}::{n.name}"
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
        ]

        return SynthesizedTask(
            blueprint=blueprint,
            instruction_md=instruction_md,
            patch_text=patch_text,
            feature_test_filename=feature_test_filename,
            feature_test_code=feature_test_code,
            fail_to_pass_ids=fail_to_pass_ids,
            pass_to_pass_ids=list(blueprint.regression_targets),
            precheck_base_passed=precheck_base_passed,
            precheck_patched_passed=precheck_patched_passed,
            warnings=warnings,
        )
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree_dir)],
            cwd=repo_ctx.repo_path,
            capture_output=True,
            check=False,
        )
        shutil.rmtree(tmp_root, ignore_errors=True)
