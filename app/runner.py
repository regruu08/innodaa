"""Service layer wrapping the unchanged Track 1 factory for web prototype execution."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from factory.composer import RECIPES, SOURCE
from factory.families import (
    FAMILY_DEFINITIONS,
    FamilyDefinition,
    build_blueprint_for_family,
    evaluate_family_novelty,
    target_novelty_hits,
)
from factory.harbor_runner import check_static_package, harbor_checksum
from factory.model_client import GeneratorBackend
from factory.packager import export_harbor_package
from factory.repo_inspector import inspect_repository
from factory.scorer import compute_reward, load_manifest_ids, parse_junit_outcomes
from factory.specs import BASE_COMMIT, RepoContext, SynthesizedTask
from factory.synthesizer import pytest_environment, synthesize_task

ROOT_DIR = Path(__file__).resolve().parents[1]
JUDGE_FINAL_DIR = ROOT_DIR / "runs" / "judge-final"
_DOWNLOADS = tempfile.TemporaryDirectory(prefix="innodaa-downloads-")
DOWNLOAD_DIR = Path(_DOWNLOADS.name)
MAX_DOWNLOADS = 20

_WORKTREE_LOCK = threading.Lock()
_FAMILY_BY_ID: dict[str, FamilyDefinition] = {f.task_id: f for f in FAMILY_DEFINITIONS}
ALLOWED_TASK_IDS = (*_FAMILY_BY_ID, *RECIPES)

StageCallback = Callable[[str, str, dict[str, Any] | None], None]


class RunnerBusyError(RuntimeError):
    """Raised when an exclusive live worktree run is already executing."""


def resolve_click_repo() -> Path:
    """Resolve the pinned local Click 8.5.1 repository path without shell lookups."""
    configured = os.environ.get("INNO_CLICK_REPO", "").strip()
    if configured:
        return Path(configured).resolve()
    opt_click = Path("/opt/click")
    if (opt_click / ".git").exists():
        return opt_click
    return (ROOT_DIR.parent / "click").resolve()


def resolve_click_python() -> Path:
    """Resolve the Python interpreter with Click's pytest runtime available."""
    configured = os.environ.get("INNO_CLICK_PYTHON", "").strip()
    if configured:
        return Path(configured)
    for rel in (".venvs/click/Scripts/python.exe", ".venvs/click/bin/python"):
        candidate = ROOT_DIR / rel
        if candidate.is_file():
            return candidate
    return Path(sys.executable)


def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path.name}")
    return data


def _resolve_under(base_dir: Path, rel_path: str) -> Path:
    resolved = (base_dir / rel_path).resolve(strict=True)
    if not resolved.is_relative_to(base_dir.resolve()):
        raise ValueError(f"Path escapes {base_dir.name}: {rel_path}")
    return resolved


def _readiness(repo: Path, python: Path) -> str | None:
    """Probe once at startup. Task execution always rechecks the source tree."""
    if not (repo / ".git").exists():
        return "Connect the pinned Click checkout with INNO_CLICK_REPO."
    try:
        refs = subprocess.run(
            ["git", "rev-parse", "HEAD", "origin/main"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=8,
            check=True,
        ).stdout.splitlines()
        if len(refs) != 2 or refs[0] != BASE_COMMIT:
            return "Check out Click 8.5.1 and fetch origin/main."
        if subprocess.run(
            ["git", "status", "--porcelain"], cwd=repo, capture_output=True, timeout=8, check=True
        ).stdout:
            return "Use a clean Click checkout for live tasks."
    except (OSError, subprocess.SubprocessError):
        return "Check Git and the Click origin/main reference."
    try:
        subprocess.run(
            [str(python), "-I", "-c", "import pytest"], check=True, timeout=15, capture_output=True
        )
    except (OSError, subprocess.SubprocessError):
        return "Set INNO_CLICK_PYTHON to an interpreter with pytest installed."
    return None


def get_health_info() -> dict[str, Any]:
    """Report startup readiness without disclosing filesystem paths."""
    packages_dir = JUDGE_FINAL_DIR / "packages"
    pkg_count = (
        sum(1 for entry in packages_dir.iterdir() if entry.is_dir()) if packages_dir.is_dir() else 0
    )
    issue = _readiness(resolve_click_repo(), resolve_click_python())
    return {
        "status": "ok",
        "git_sha": os.environ.get("INNO_GIT_SHA", "dev"),
        "base_commit": BASE_COMMIT,
        "click_repo_ready": issue is None,
        "setup_issue": issue,
        "judge_final_packages": pkg_count,
    }


def _clean_trial_record(trial_path: Path, role: str) -> dict[str, Any]:
    trial = _read_json(trial_path)
    verifier_dir = trial_path.parent / "verifier"
    summary_path = verifier_dir / "outcome-summary.json"
    summary = _read_json(summary_path) if summary_path.is_file() else {}
    rewards = (trial.get("verifier_result") or {}).get("rewards") or {}
    return {
        "trial_id": trial.get("id"),
        "agent": (trial.get("agent_info") or {}).get("name") or role,
        "finished_at": trial.get("finished_at"),
        "exception": bool(trial.get("exception_info")),
        "reward": rewards.get("reward"),
        "feature_total": summary.get("feature_total"),
        "feature_passed": summary.get("feature_passed"),
        "regression_total": summary.get("regression_total"),
        "regression_passed": summary.get("regression_passed"),
        "valid": summary.get("valid"),
        "feature_outcomes": summary.get("feature_outcomes", {}),
        "regression_outcomes": summary.get("regression_outcomes", {}),
    }


def get_portfolio_summary() -> dict[str, Any]:
    """Load the 5 delivered tasks from runs/judge-final/batch-index.json with zero local paths."""
    index_path = JUDGE_FINAL_DIR / "batch-index.json"
    index = _read_json(index_path)
    rows = index.get("tasks")
    if not isinstance(rows, list):
        raise ValueError("Malformed batch-index.json: missing tasks list")

    tasks: list[dict[str, Any]] = []
    for row in rows:
        pkg_rel = str(row["package"])
        pkg_dir = _resolve_under(JUDGE_FINAL_DIR, pkg_rel)
        task_id = pkg_dir.name
        family = _FAMILY_BY_ID.get(task_id)
        instruction_md = (pkg_dir / "instruction.md").read_text(encoding="utf-8")
        patch_text = (pkg_dir / "solution" / "feature.patch").read_text(encoding="utf-8")
        fail_ids = load_manifest_ids(pkg_dir / "tests" / "fail_to_pass.json")
        pass_ids = load_manifest_ids(pkg_dir / "tests" / "pass_to_pass.json")

        nop_path = _resolve_under(JUDGE_FINAL_DIR, str(row["nop"]))
        oracle_path = _resolve_under(JUDGE_FINAL_DIR, str(row["oracle"]))
        tasks.append(
            {
                "task_id": task_id,
                "dimension": family.dimension if family else task_id,
                "title": family.title if family else task_id,
                "summary": family.expected_behavior if family else "",
                "edge_case": family.edge_case if family else "",
                "package_rel": pkg_rel,
                "instruction_md": instruction_md,
                "feature_patch": patch_text,
                "fail_to_pass": fail_ids,
                "pass_to_pass": pass_ids,
                "nop": _clean_trial_record(nop_path, "nop"),
                "oracle": _clean_trial_record(oracle_path, "oracle"),
            }
        )

    return {
        "batch_index": "runs/judge-final/batch-index.json",
        "base_commit": BASE_COMMIT,
        "task_count": len(tasks),
        "tasks": tasks,
    }


def run_verify_batch() -> dict[str, Any]:
    """Verify all 5 packages and 10 raw JUnit XML trials in runs/judge-final/ offline."""
    index = _read_json(JUDGE_FINAL_DIR / "batch-index.json")
    rows = index.get("tasks")
    if not isinstance(rows, list) or len(rows) != 5:
        raise ValueError("Expected exactly 5 task rows in runs/judge-final/batch-index.json")

    seen_names: set[str] = set()
    seen_hashes: set[str] = set()
    seen_trials: set[str] = set()
    package_results: list[dict[str, Any]] = []
    verified_trials = 0

    for row in rows:
        pkg_dir = _resolve_under(JUDGE_FINAL_DIR, str(row["package"]))
        static = check_static_package(pkg_dir, expected_base_sha=BASE_COMMIT)
        name = pkg_dir.name
        digest = str(static["content_sha256"])
        if name in seen_names or digest in seen_hashes:
            raise ValueError(f"Duplicate package name or digest: {name}")
        seen_names.add(name)
        seen_hashes.add(digest)

        if name not in ALLOWED_TASK_IDS:
            raise ValueError("Unknown package")
        checksum = harbor_checksum(pkg_dir)
        features = load_manifest_ids(pkg_dir / "tests" / "fail_to_pass.json")
        regressions = load_manifest_ids(pkg_dir / "tests" / "pass_to_pass.json")
        role_summaries: dict[str, dict[str, Any]] = {}

        for role, expected_reward in (("nop", 0.0), ("oracle", 1.0)):
            trial_path = _resolve_under(JUDGE_FINAL_DIR, str(row[role]))
            trial = _read_json(trial_path)
            if trial.get("task_name") != name or trial.get("task_checksum") != checksum:
                raise ValueError(f"Package identity mismatch for {name}/{role}")
            trial_id = str(trial.get("id") or "")
            if not trial_id or trial_id in seen_trials or not trial.get("finished_at"):
                raise ValueError(f"Invalid or duplicate trial ID for {name}/{role}")
            seen_trials.add(trial_id)

            if trial.get("exception_info") or any(
                s.get("exception_info") for s in (trial.get("step_results") or [])
            ):
                raise ValueError(f"Trial recorded execution exception for {name}/{role}")
            if (trial.get("agent_info") or {}).get("name") != role:
                raise ValueError(f"Agent role mismatch for {name}/{role}")

            reward_val = ((trial.get("verifier_result") or {}).get("rewards") or {}).get("reward")
            if (
                isinstance(reward_val, bool)
                or not isinstance(reward_val, (int, float))
                or float(reward_val) != expected_reward
            ):
                raise ValueError(f"Unexpected reward for {name}/{role}: {reward_val}")

            xml_path = trial_path.parent / "verifier" / "step3-combined.xml"
            if not xml_path.is_file():
                raise ValueError(f"Missing step3-combined.xml for {name}/{role}")

            outcomes, unexpected, suite_errors = parse_junit_outcomes(
                xml_path, features + regressions
            )
            score = compute_reward(features, regressions, outcomes, unexpected, suite_errors)
            expected_feat = len(features) if role == "oracle" else 0
            if (
                not score.valid
                or score.regression_failed != 0
                or score.feature_passed != expected_feat
                or score.reward != expected_reward
            ):
                raise ValueError(
                    f"JUnit XML check failed for {name}/{role}: {score.invalid_reasons}"
                )

            verifier = xml_path.parent
            summary = _read_json(verifier / "outcome-summary.json")
            if (
                summary != score.to_dict()
                or float((verifier / "reward.txt").read_text()) != score.reward
            ):
                raise ValueError(f"Inconsistent verifier files for {name}/{role}")
            verified_trials += 1
            role_summaries[role] = {
                "trial_id": trial_id,
                "reward": score.reward,
                "feature_passed": score.feature_passed,
                "feature_total": score.feature_total,
                "regression_passed": score.regression_passed,
                "regression_total": score.regression_total,
                "valid": score.valid,
            }

        package_results.append(
            {
                "task_id": name,
                "content_sha256": digest,
                "feature_ids": static["feature_ids"],
                "regression_ids": static["regression_ids"],
                "nop": role_summaries["nop"],
                "oracle": role_summaries["oracle"],
            }
        )

    return {
        "verified": True,
        "verified_packages": len(package_results),
        "verified_trials": verified_trials,
        "base_commit": BASE_COMMIT,
        "packages": package_results,
    }


def _evaluate_novelty(repo_ctx: RepoContext, family: FamilyDefinition) -> dict[str, Any]:
    novelty = evaluate_family_novelty(family, repo_ctx)
    relevant_base, relevant_upstream = target_novelty_hits(family, novelty)
    return {
        "task_id": family.task_id,
        "dimension": family.dimension,
        "title": family.title,
        "target_files": list(family.target_files),
        "keywords": list(novelty.keywords),
        "is_target_novel": novelty.is_novel,
        "target_base_hits": relevant_base,
        "target_upstream_hits": relevant_upstream,
        "upstream_sha": novelty.upstream_sha,
    }


def run_repo_inspection() -> dict[str, Any]:
    """Run read-only AST, regression, and upstream novelty inspection on pinned Click."""
    click_repo = resolve_click_repo()
    repo_ctx = inspect_repository(click_repo, BASE_COMMIT)
    sample_symbols = [
        {
            "key": key,
            "file_path": loc.file_path,
            "symbol": loc.symbol,
            "start_line": loc.start_line,
            "end_line": loc.end_line,
        }
        for key, loc in list(repo_ctx.symbol_locations.items())[:10]
    ]
    families = [_evaluate_novelty(repo_ctx, family) for family in FAMILY_DEFINITIONS]
    return {
        "project_name": repo_ctx.project_name,
        "project_version": repo_ctx.project_version,
        "base_commit": repo_ctx.base_commit,
        "upstream_head": repo_ctx.upstream_head,
        "clean_status": repo_ctx.clean_status,
        "requires_python": repo_ctx.requires_python,
        "license_id": repo_ctx.license_id,
        "symbol_count": len(repo_ctx.symbol_locations),
        "sample_symbols": sample_symbols,
        "regression_count": len(repo_ctx.collected_regressions),
        "sample_regressions": list(repo_ctx.collected_regressions[:10]),
        "families": families,
    }


def _emit(
    on_stage: StageCallback | None,
    stage: str,
    message: str,
    detail: dict[str, Any] | None = None,
) -> None:
    if on_stage is not None:
        on_stage(stage, message, detail)


def _prune_downloads() -> None:
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(
        DOWNLOAD_DIR.glob("*.zip"),
        key=lambda path: path.stat().st_mtime,
    )
    while len(existing) >= MAX_DOWNLOADS:
        oldest = existing.pop(0)
        oldest.unlink(missing_ok=True)


def _write_package_zip(pkg_dir: Path, task_id: str) -> str:
    _prune_downloads()
    download_id = uuid.uuid4().hex
    zip_path = DOWNLOAD_DIR / f"{download_id}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(
            pkg_dir.rglob("*"), key=lambda path: path.relative_to(pkg_dir).as_posix()
        ):
            if file_path.is_file():
                rel = file_path.relative_to(pkg_dir).as_posix()
                entry = zipfile.ZipInfo(f"{task_id}/{rel}")
                entry.create_system = 3
                entry.external_attr = (0o100755 if file_path.suffix == ".sh" else 0o100644) << 16
                archive.writestr(entry, file_path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    return download_id


def _run_pytest_with_score(
    click_python: Path,
    worktree_dir: Path,
    xml_path: Path,
    feature_ids: list[str],
    regression_ids: list[str],
) -> tuple[int, dict[str, Any], str]:
    wt_env = pytest_environment(worktree_dir)
    proc = subprocess.run(
        [
            str(click_python),
            "-m",
            "pytest",
            "-v",
            f"--junitxml={xml_path}",
            *feature_ids,
            *regression_ids,
        ],
        cwd=worktree_dir,
        env=wt_env,
        timeout=120,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    outcomes, unexpected, suite_errors = parse_junit_outcomes(
        xml_path, [*feature_ids, *regression_ids]
    )
    score = compute_reward(feature_ids, regression_ids, outcomes, unexpected, suite_errors)
    if (
        not score.valid
        or score.regression_failed
        or proc.returncode != int(score.feature_failed > 0)
    ):
        raise RuntimeError("Invalid test execution or regression failure")
    # Only publish structured pytest results. Raw stdout can contain host paths.
    tail = "\n".join(f"{outcome.upper()} {node}" for node, outcome in outcomes.items())
    return proc.returncode, score.to_dict(), tail


def _cleanup_worktree(click_repo: Path, worktree_dir: Path, tmp_root: Path) -> None:
    subprocess.run(
        ["git", "worktree", "remove", "--force", str(worktree_dir)],
        cwd=click_repo,
        capture_output=True,
        check=False,
    )
    shutil.rmtree(tmp_root, ignore_errors=True)


def _validate_task_id(task_id: str) -> None:
    if task_id not in ALLOWED_TASK_IDS:
        raise ValueError(f"Unsupported task_id {task_id!r}; expected one of {ALLOWED_TASK_IDS}")


def _prepare_synthesized(
    task_id: str,
    *,
    precheck: bool = False,
) -> tuple[Path, Path, RepoContext, SynthesizedTask]:
    _validate_task_id(task_id)
    click_repo = resolve_click_repo()
    click_python = resolve_click_python()
    repo_ctx = inspect_repository(click_repo, BASE_COMMIT)
    recipe = RECIPES.get(task_id)
    family = recipe.family(repo_ctx) if recipe else _FAMILY_BY_ID[task_id]
    backend = GeneratorBackend(mode="local-ast", model_id="none (local AST synthesizer)")
    blueprint = build_blueprint_for_family(family, repo_ctx, backend)
    # Generation runs both suites below. Mutation needs a proven green reference first.
    synthesized = synthesize_task(
        repo_ctx, blueprint, backend, click_python=click_python if precheck else None
    )
    return click_repo, click_python, repo_ctx, synthesized


def _apply_patch(worktree: Path, task: SynthesizedTask) -> None:
    subprocess.run(
        ["git", "apply", "-"],
        cwd=worktree,
        input=task.patch_text.encode(),
        check=True,
        capture_output=True,
        timeout=30,
    )


def run_live_generation(task_id: str, on_stage: StageCallback | None = None) -> dict[str, Any]:
    """Run live local-ast synthesis, base vs. patched pytest scoring, and Harbor ZIP export."""
    _validate_task_id(task_id)

    if not _WORKTREE_LOCK.acquire(blocking=False):
        raise RunnerBusyError(
            "Another live synthesis or mutation run is currently in progress. Retry in ~10 seconds."
        )

    started = time.perf_counter()
    try:
        _emit(on_stage, "worktree", f"Inspecting Click 8.5.1 and preparing {task_id}...", None)
        click_repo, click_python, repo_ctx, synthesized = _prepare_synthesized(task_id)
        blueprint = synthesized.blueprint

        _emit(
            on_stage,
            "base_pytest",
            "Running clean-base precheck (pytest before patch)...",
            None,
        )

        tmp_root = Path(tempfile.mkdtemp(prefix="innodaa-live-"))
        worktree_dir = tmp_root / "wt"
        try:
            subprocess.run(
                ["git", "worktree", "add", "--detach", str(worktree_dir), BASE_COMMIT],
                cwd=click_repo,
                capture_output=True,
                text=True,
                check=True,
            )
            test_path = worktree_dir / "tests" / synthesized.feature_test_filename
            test_path.write_text(synthesized.feature_test_code, encoding="utf-8", newline="\n")
            _, nop_score, nop_tail = _run_pytest_with_score(
                click_python,
                worktree_dir,
                tmp_root / "nop.xml",
                synthesized.fail_to_pass_ids,
                synthesized.pass_to_pass_ids,
            )

            if nop_score["feature_passed"] != 0:
                raise RuntimeError("Feature already passes on the base revision")
            _emit(on_stage, "patch", "Applying solution/feature.patch to a clean checkout.")
            _apply_patch(worktree_dir, synthesized)
            _emit(
                on_stage,
                "patched_pytest",
                "Running patched suite against feature.patch...",
                {"nop_reward": nop_score["reward"]},
            )
            _, oracle_score, oracle_tail = _run_pytest_with_score(
                click_python,
                worktree_dir,
                tmp_root / "oracle.xml",
                synthesized.fail_to_pass_ids,
                synthesized.pass_to_pass_ids,
            )
        finally:
            _cleanup_worktree(click_repo, worktree_dir, tmp_root)

        if not nop_score["valid"] or nop_score["reward"] != 0.0:
            raise RuntimeError(f"Expected nop reward 0.0, observed {nop_score}")
        if not oracle_score["valid"] or oracle_score["reward"] != 1.0:
            raise RuntimeError(f"Expected oracle reward 1.0, observed {oracle_score}")

        with tempfile.TemporaryDirectory(prefix="innodaa-export-") as export_dir_raw:
            pkg_dir = export_harbor_package(repo_ctx, synthesized, Path(export_dir_raw))
            static = check_static_package(pkg_dir, expected_base_sha=BASE_COMMIT)
            download_id = _write_package_zip(pkg_dir, task_id)

        elapsed_sec = round(time.perf_counter() - started, 2)
        payload: dict[str, Any] = {
            "task_id": task_id,
            "dimension": blueprint.dimension,
            "edge_case": blueprint.edge_case,
            "requirement_to_tests": blueprint.requirement_to_tests,
            "regression_targets": blueprint.regression_targets,
            "novelty": blueprint.novelty.summary,
            "strategy": "compose" if task_id in RECIPES else "portfolio",
            "title": blueprint.title,
            "base_commit": BASE_COMMIT,
            "upstream_head": repo_ctx.upstream_head,
            "generation_mode": "local-ast",
            "elapsed_sec": elapsed_sec,
            "content_sha256": static["content_sha256"],
            "download_id": download_id,
            "nop_score": nop_score,
            "oracle_score": oracle_score,
            "nop_stdout_tail": nop_tail,
            "oracle_stdout_tail": oracle_tail,
            "instruction_md": synthesized.instruction_md,
            "feature_patch": synthesized.patch_text,
            "feature_test_filename": synthesized.feature_test_filename,
        }
        _emit(
            on_stage,
            "zip_ready",
            f"Verified {task_id} (nop=0.0, oracle=1.0) and exported Harbor ZIP.",
            {"download_id": download_id, "content_sha256": static["content_sha256"]},
        )
        return payload
    finally:
        _WORKTREE_LOCK.release()


_MUTATION_SPECS: dict[str, tuple[str, str, str, str]] = {
    "click-prompt-retry-limit": (
        "src/click/termui.py",
        '        echo(_("Error: The two entered values do not match."), err=err)\n'
        "        attempts += 1",
        '        echo(_("Error: The two entered values do not match."), err=err)\n'
        "        attempts += 0  # mutation: omit confirmation-mismatch increment",
        "Omitted confirmation-mismatch retry counter (`attempts += 1`) in `click.prompt`",
    ),
    "click-mutex-option-groups": (
        "src/click/core.py",
        "            if is_required and not provided:",
        "            if False and is_required and not provided:  # mutation: skip required check",
        "Disabled `mutex_required` enforcement inside `Command._validate_mutex_groups`",
    ),
    "click-group-help-sections": (
        "src/click/core.py",
        "        column_width = min(30, max(len(name) for name, _cmd in commands))",
        "        column_width = 0  # mutation: break shared cross-section help alignment",
        "Zeroed shared `column_width` in `Group.format_commands` across custom help sections",
    ),
    "click-completion-ranking": (
        "src/click/shell_completion.py",
        "        if self.rank_by_priority:\n            return sorted(items, key=lambda item: -item.priority)",
        "        if self.rank_by_priority:\n"
        "            return items  # mutation: bypass descending priority sort",
        "Bypassed `priority` sorting when `ShellComplete(..., rank_by_priority=True)` is active",
    ),
    "click-choice-aliases": (
        "src/click/types.py",
        "            for alias_key, target in self.aliases.items():\n"
        "                if self.normalize_choice(choice=alias_key, ctx=ctx) == normed_value:",
        "            for alias_key, target in self.aliases.items():\n"
        "                if False and self.normalize_choice(choice=alias_key, ctx=ctx) == normed_value:  # mutation",
        "Bypassed alias resolution fallback inside `Choice.convert`",
    ),
}


def run_mutation_control(task_id: str) -> dict[str, Any]:
    """Inject a targeted bug into the oracle solution and prove tests catch it (< 1.0)."""
    _validate_task_id(task_id)

    if not _WORKTREE_LOCK.acquire(blocking=False):
        raise RunnerBusyError(
            "Another live synthesis or mutation run is currently in progress. Retry in ~10 seconds."
        )

    started = time.perf_counter()
    try:
        click_repo, click_python, _, synthesized = _prepare_synthesized(task_id, precheck=True)

        recipe = RECIPES.get(task_id)
        if recipe:
            rel_target = SOURCE
            needle = f"        limit = self.{recipe.guard}"
            mutated = "        limit = None"
            description = f"Disabled {recipe.guard} after {recipe.switch} processing."
        else:
            rel_target, needle, mutated, description = _MUTATION_SPECS[task_id]
        tmp_root = Path(tempfile.mkdtemp(prefix="innodaa-mut-"))
        worktree_dir = tmp_root / "wt"
        try:
            subprocess.run(
                ["git", "worktree", "add", "--detach", str(worktree_dir), BASE_COMMIT],
                cwd=click_repo,
                capture_output=True,
                text=True,
                check=True,
            )
            _apply_patch(worktree_dir, synthesized)
            subprocess.run(
                ["git", "add", "--", rel_target], cwd=worktree_dir, capture_output=True, check=True
            )
            target_file = worktree_dir / rel_target
            source_text = target_file.read_text(encoding="utf-8")
            if needle not in source_text:
                raise RuntimeError(f"Mutation anchor missing in {rel_target} for {task_id}")
            target_file.write_text(
                source_text.replace(needle, mutated, 1),
                encoding="utf-8",
                newline="\n",
            )
            mut_diff = subprocess.run(
                ["git", "diff", "--no-color"],
                cwd=worktree_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            ).stdout.replace("\r\n", "\n")

            (worktree_dir / "tests" / synthesized.feature_test_filename).write_text(
                synthesized.feature_test_code, encoding="utf-8", newline="\n"
            )
            rc, score, tail = _run_pytest_with_score(
                click_python,
                worktree_dir,
                tmp_root / "mut.xml",
                synthesized.fail_to_pass_ids,
                synthesized.pass_to_pass_ids,
            )
        finally:
            _cleanup_worktree(click_repo, worktree_dir, tmp_root)

        if float(score["reward"]) >= 1.0:
            raise RuntimeError(f"Mutation escaped detection for {task_id}: {score}")

        return {
            "task_id": task_id,
            "mutation_description": description,
            "mutation_diff": mut_diff,
            "pytest_returncode": rc,
            "caught": True,
            "score": score,
            "pytest_stdout_tail": tail,
            "elapsed_sec": round(time.perf_counter() - started, 2),
        }
    finally:
        _WORKTREE_LOCK.release()
