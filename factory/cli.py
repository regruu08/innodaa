"""CLI entry point for the Innodata Track 1 Coding Task Factory."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from factory.composer import RECIPES, compose_batch
from factory.families import build_blueprint_for_family
from factory.harbor_runner import (
    check_static_package,
    resolve_harbor_bin,
    run_harbor_trial,
    trial_matches_manifest,
)
from factory.model_client import resolve_backend
from factory.packager import export_harbor_package
from factory.repo_inspector import inspect_repository
from factory.specs import BASE_COMMIT, AttemptRecord, FeatureBlueprint, RepoContext
from factory.synthesizer import select_portfolio, synthesize_task


def _default_click_python() -> Path | None:
    candidate = Path.cwd() / ".venvs" / "click" / "Scripts" / "python.exe"
    if candidate.is_file():
        return candidate
    posix_candidate = Path.cwd() / ".venvs" / "click" / "bin" / "python"
    if posix_candidate.is_file():
        return posix_candidate
    return None


def _blueprint_manifest_entry(blueprint: FeatureBlueprint, repo_ctx: RepoContext) -> dict[str, Any]:
    """Serialize blueprint and inspected novelty/AST evidence for run_manifest.json."""
    return {
        "task_id": blueprint.task_id,
        "dimension": blueprint.dimension,
        "title": blueprint.title,
        "cli_example": blueprint.cli_example,
        "expected_behavior": blueprint.expected_behavior,
        "edge_case": blueprint.edge_case,
        "preserved_behavior": blueprint.preserved_behavior,
        "target_files": blueprint.target_files,
        "regression_targets": blueprint.regression_targets,
        "requirement_to_tests": blueprint.requirement_to_tests,
        "novelty": {
            "scope": blueprint.target_files,
            "keywords": blueprint.novelty.keywords,
            "base_hits": blueprint.novelty.base_hits,
            "upstream_sha": blueprint.novelty.upstream_sha,
            "upstream_hits": blueprint.novelty.upstream_hits,
            "changelog_hits": blueprint.novelty.changelog_hits,
            "is_novel": blueprint.novelty.is_novel,
            "summary": blueprint.novelty.summary,
        },
        "symbol_locations": {
            k: {
                "file_path": v.file_path,
                "symbol": v.symbol,
                "start_line": v.start_line,
                "end_line": v.end_line,
            }
            for k, v in repo_ctx.symbol_locations.items()
            if any(k.startswith(f"{tf}:") for tf in blueprint.target_files)
            and k.endswith(
                (
                    "Command.parse_args",
                    "Command.__init__",
                    "Option.__init__",
                    "Group.__init__",
                    "Group.format_commands",
                    "ParameterSource",
                    "prompt",
                    "CompletionItem.__init__",
                    "ShellComplete.__init__",
                    "ShellComplete.get_completions",
                    "Choice.__init__",
                    "Choice.convert",
                    "Argument.__init__",
                    "Parameter.type_cast_value",
                    "Parameter.process_value",
                )
            )
        },
    }


def _cmd_generate(args: argparse.Namespace) -> int:
    t_start = time.monotonic()
    out_dir = Path(args.out).resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        raise ValueError(f"Output directory must be empty for fresh generation: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    repo_ctx = inspect_repository(Path(args.repo), args.base)
    if not repo_ctx.clean_status:
        raise ValueError(
            f"Input checkout is dirty at {repo_ctx.repo_path}; clean checkout required."
        )

    backend = resolve_backend(args.provider, args.model)
    click_python = (
        Path(args.click_python).resolve() if args.click_python else _default_click_python()
    )
    if click_python is not None and not click_python.is_file():
        raise ValueError("Click interpreter does not exist")
    harbor_bin = (
        resolve_harbor_bin(Path(args.harbor_bin) if args.harbor_bin else None)
        if args.run_harbor
        else None
    )

    if args.recipe and args.count != 1:
        raise ValueError("--recipe selects one task. Use --compose to generate a batch.")
    if args.seed is not None and not args.compose:
        raise ValueError("--seed requires --compose")
    if args.compose or args.recipe:
        recipes = (
            [RECIPES[args.recipe]] if args.recipe else compose_batch(args.count, args.seed or 0)
        )
        portfolio = [
            build_blueprint_for_family(r.family(repo_ctx), repo_ctx, backend) for r in recipes
        ]
    else:
        portfolio = select_portfolio(repo_ctx, args.count, backend)
    packages_dir = out_dir / "packages"
    attempts_dir = out_dir / "attempts"
    attempts_dir.mkdir(parents=True, exist_ok=True)

    task_records: list[dict[str, Any]] = []
    batch_index_rows: list[dict[str, Any]] = []
    accepted_count = 0

    for idx, blueprint in enumerate(portfolio, 1):
        attempt_dir = attempts_dir / f"attempt-{idx:03d}-{blueprint.task_id}"
        attempt_dir.mkdir(parents=True, exist_ok=True)
        t_task = time.monotonic()

        synthesized = synthesize_task(repo_ctx, blueprint, backend, click_python=click_python)
        task_dir = export_harbor_package(repo_ctx, synthesized, packages_dir)
        static_info = check_static_package(task_dir, expected_base_sha=repo_ctx.base_commit)

        nop_outcome = None
        oracle_outcome = None
        status = "GENERATED_UNVERIFIED"
        reason = "Static checks passed; Harbor trials skipped via --no-run-harbor."

        if args.run_harbor and harbor_bin is not None:
            nop_outcome = run_harbor_trial(
                task_dir=task_dir,
                agent="nop",
                jobs_dir=out_dir / "harbor" / blueprint.task_id / "nop",
                harbor_bin=harbor_bin,
            )
            oracle_outcome = run_harbor_trial(
                task_dir=task_dir,
                agent="oracle",
                jobs_dir=out_dir / "harbor" / blueprint.task_id / "oracle",
                harbor_bin=harbor_bin,
            )
            nop_ok = trial_matches_manifest(nop_outcome, task_dir)
            oracle_ok = trial_matches_manifest(oracle_outcome, task_dir)
            if nop_ok and oracle_ok:
                status = "ACCEPTED"
                accepted_count += 1
                reason = (
                    "Nop=0.0 (all features fail, all regressions pass) and Oracle=1.0 (all pass)."
                )
                if nop_outcome.trial_result_path and oracle_outcome.trial_result_path:
                    batch_index_rows.append(
                        {
                            "package": os.path.relpath(task_dir, out_dir).replace("\\", "/"),
                            "nop": os.path.relpath(nop_outcome.trial_result_path, out_dir).replace(
                                "\\", "/"
                            ),
                            "oracle": os.path.relpath(
                                oracle_outcome.trial_result_path, out_dir
                            ).replace("\\", "/"),
                        }
                    )
            else:
                status = "REJECTED"
                reason = f"Harbor validation failed (nop_ok={nop_ok}, oracle_ok={oracle_ok})."

        attempt = AttemptRecord(
            attempt=idx,
            task_id=blueprint.task_id,
            dimension=blueprint.dimension,
            generation_mode=backend.mode,
            model_id=backend.model_id,
            status=status,
            reason=reason,
            package_dir=str(task_dir),
            content_sha256=static_info["content_sha256"],
            nop_reward=nop_outcome.reward if nop_outcome else None,
            oracle_reward=oracle_outcome.reward if oracle_outcome else None,
        )
        attempt_payload = {
            "elapsed_sec": round(time.monotonic() - t_task, 2),
            "blueprint": _blueprint_manifest_entry(blueprint, repo_ctx),
            "local_prechecks": {
                "base": synthesized.precheck_base_passed if click_python else None,
                "patched": synthesized.precheck_patched_passed if click_python else None,
            },
            "static_check": static_info,
            "attempt": attempt.to_dict(),
            "nop": nop_outcome.to_dict() if nop_outcome else None,
            "oracle": oracle_outcome.to_dict() if oracle_outcome else None,
        }
        (attempt_dir / "attempt.json").write_text(
            json.dumps(attempt_payload, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        task_records.append(attempt_payload)

    total_elapsed = round(time.monotonic() - t_start, 2)
    manifest = {
        "strategy": "compose" if args.compose or args.recipe else "portfolio",
        "seed": (args.seed or 0) if args.compose else None,
        "generated_at": datetime.now().astimezone().isoformat(),
        "elapsed_sec": total_elapsed,
        "repo": str(repo_ctx.repo_path),
        "base_commit": repo_ctx.base_commit,
        "upstream_head": repo_ctx.upstream_head,
        "generation_mode": backend.mode,
        "model_id": backend.model_id,
        "requested_count": args.count,
        "accepted_count": accepted_count if args.run_harbor else None,
        "tasks": task_records,
    }
    manifest_path = out_dir / "run_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    if args.run_harbor and len(batch_index_rows) == args.count:
        (out_dir / "batch-index.json").write_text(
            json.dumps({"tasks": batch_index_rows}, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    summary = {
        "requested_count": args.count,
        "generated_count": len(task_records),
        "accepted_count": accepted_count if args.run_harbor else None,
        "elapsed_sec": total_elapsed,
        "out_dir": str(out_dir),
        "manifest": str(manifest_path),
        "packages": [
            {
                "task_id": r["attempt"]["task_id"],
                "status": r["attempt"]["status"],
                "content_sha256": r["static_check"]["content_sha256"],
                "feature_ids": r["static_check"]["feature_ids"],
                "regression_ids": r["static_check"]["regression_ids"],
            }
            for r in task_records
        ],
    }
    print(json.dumps(summary, indent=2))
    if args.run_harbor:
        return 0 if accepted_count == args.count else 1
    return 0 if len(task_records) == args.count else 1


def _cmd_validate(args: argparse.Namespace) -> int:
    task_dir = Path(args.task).resolve()
    out_dir = Path(args.out).resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        raise ValueError(f"Output directory must be empty for fresh validation: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    static_info = check_static_package(task_dir, expected_base_sha=BASE_COMMIT)
    harbor_bin = resolve_harbor_bin(Path(args.harbor_bin) if args.harbor_bin else None)
    nop_outcome = run_harbor_trial(task_dir, "nop", out_dir / "nop", harbor_bin)
    oracle_outcome = run_harbor_trial(task_dir, "oracle", out_dir / "oracle", harbor_bin)

    report = {
        "validated_at": datetime.now().astimezone().isoformat(),
        "task_dir": str(task_dir),
        "static_check": static_info,
        "nop": nop_outcome.to_dict(),
        "oracle": oracle_outcome.to_dict(),
    }
    report_path = out_dir / "validate_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "task_dir": str(task_dir),
                "content_sha256": static_info["content_sha256"],
                "nop_reward": nop_outcome.reward,
                "oracle_reward": oracle_outcome.reward,
                "report": str(report_path),
            },
            indent=2,
        )
    )
    return (
        0 if all(trial_matches_manifest(t, task_dir) for t in (nop_outcome, oracle_outcome)) else 1
    )


def build_parser() -> argparse.ArgumentParser:
    """Create the factory CLI parser."""
    parser = argparse.ArgumentParser(
        prog="python -m factory", description="Innodata Track 1 task factory"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    gen = subparsers.add_parser("generate", help="Generate Harbor task package(s) from repo")
    strategy = gen.add_mutually_exclusive_group()
    strategy.add_argument(
        "--compose",
        action="store_true",
        help="Compose sequence tasks using a transformation and a validation rule",
    )
    strategy.add_argument(
        "--recipe", choices=tuple(RECIPES), help="Generate one explicit sequence task"
    )
    gen.add_argument(
        "--seed", type=int, help="Deterministic rule selection for --compose (default 0)"
    )
    gen.add_argument("--repo", required=True, help="Path to clean local Click clone")
    gen.add_argument("--base", required=True, help="Full 40-char pinned base commit SHA")
    gen.add_argument("--count", type=int, default=1, help="Number of tasks to generate")
    gen.add_argument("--out", required=True, help="Fresh empty output directory")
    gen.add_argument(
        "--provider",
        default="local",
        choices=["local", "auto", "gemini", "openai"],
        help="Optional specification review provider (default local)",
    )
    gen.add_argument("--model", default=None, help="Explicit model ID override")
    gen.add_argument("--harbor-bin", default=None, help="Path to harbor 0.25.x executable")
    gen.add_argument("--click-python", default=None, help="Path to isolated Click venv python")
    gen.add_argument(
        "--run-harbor",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Run Harbor nop and oracle validation after generation",
    )

    val = subparsers.add_parser("validate", help="Re-validate an exported Harbor package offline")
    val.add_argument("--task", required=True, help="Path to exported task directory")
    val.add_argument("--out", required=True, help="Fresh validation output directory")
    val.add_argument("--harbor-bin", default=None, help="Path to harbor 0.25.x executable")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run CLI command."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            return _cmd_generate(args)
        if args.command == "validate":
            return _cmd_validate(args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Factory error: {exc}", file=sys.stderr)
        return 2
    return 2
