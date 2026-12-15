"""Read-only Git, AST, test-node, and upstream novelty inspection for Click."""

from __future__ import annotations

import ast
import re
import subprocess
import tomllib
from pathlib import Path

from factory.specs import BASE_COMMIT, NoveltyCheck, RepoContext, SymbolLocation


def _run_git(repo_path: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Execute a git command inside repo_path and capture UTF-8 output."""
    return subprocess.run(
        ["git", *args],
        cwd=repo_path,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=check,
    )


def _scan_python_symbols(repo_path: Path) -> dict[str, SymbolLocation]:
    """Extract class and method AST line spans from src/click/*.py."""
    locations: dict[str, SymbolLocation] = {}
    src_dir = repo_path / "src" / "click"
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Expected Click package directory at {src_dir}")

    for py_file in sorted(src_dir.glob("*.py")):
        rel = py_file.relative_to(repo_path).as_posix()
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                end_line = node.end_lineno or node.lineno
                locations[f"{rel}:{node.name}"] = SymbolLocation(
                    file_path=rel,
                    symbol=node.name,
                    start_line=node.lineno,
                    end_line=end_line,
                )
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        c_end = child.end_lineno or child.lineno
                        locations[f"{rel}:{node.name}.{child.name}"] = SymbolLocation(
                            file_path=rel,
                            symbol=f"{node.name}.{child.name}",
                            start_line=child.lineno,
                            end_line=c_end,
                        )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                end_line = node.end_lineno or node.lineno
                locations[f"{rel}:{node.name}"] = SymbolLocation(
                    file_path=rel,
                    symbol=node.name,
                    start_line=node.lineno,
                    end_line=end_line,
                )
    return locations


def _collect_ast_test_nodes(repo_path: Path, test_files: list[str]) -> list[str]:
    """Inspect test files via AST to enumerate top-level non-parametrized test node IDs."""
    collected: list[str] = []
    for rel in test_files:
        path = repo_path / rel
        if not path.is_file():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                is_param = any(
                    (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "parametrize"
                    )
                    or (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "skip"
                    )
                    or (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "skipif"
                    )
                    for dec in node.decorator_list
                )
                if not is_param:
                    collected.append(f"{rel}::{node.name}")
    return collected


def check_keyword_novelty(
    repo_path: Path,
    keywords: list[str],
    upstream_sha: str | None,
) -> NoveltyCheck:
    """Search pinned source, CHANGES.md, and upstream ref for conflicting symbols/rules."""
    pattern = re.compile("|".join(re.escape(k) for k in keywords), re.IGNORECASE)
    base_hits: dict[str, list[str]] = {}
    for py_file in sorted((repo_path / "src" / "click").glob("*.py")):
        rel = py_file.relative_to(repo_path).as_posix()
        matches: list[str] = []
        for idx, line in enumerate(py_file.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line):
                matches.append(f"L{idx}: {line.strip()}")
        if matches:
            base_hits[rel] = matches[:10]

    changelog_hits: list[str] = []
    changelog = repo_path / "CHANGES.md"
    if changelog.is_file():
        for idx, line in enumerate(changelog.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line):
                changelog_hits.append(f"CHANGES.md:L{idx}: {line.strip()}")

    upstream_hits: dict[str, list[str]] = {}
    if upstream_sha:
        for kw in keywords:
            proc = _run_git(
                repo_path,
                "grep",
                "-n",
                "-F",
                "-i",
                kw,
                upstream_sha,
                "--",
                "src/click",
                "CHANGES.md",
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                upstream_hits[kw] = [
                    line.removeprefix(f"{upstream_sha}:") for line in proc.stdout.splitlines()
                ]
            elif proc.returncode not in (0, 1):
                raise RuntimeError(
                    f"Could not inspect upstream revision {upstream_sha}: {proc.stderr.strip()}"
                )

    is_novel = not base_hits and not upstream_hits and not changelog_hits
    summary = (
        "No matching symbols or rules found at base commit, CHANGES.md, or upstream HEAD."
        if is_novel
        else f"Found existing hits: base={list(base_hits)}, upstream={list(upstream_hits)}"
    )
    return NoveltyCheck(
        keywords=keywords,
        base_hits=base_hits,
        upstream_sha=upstream_sha,
        upstream_hits=upstream_hits,
        changelog_hits=changelog_hits[:10],
        is_novel=is_novel,
        summary=summary,
    )


def inspect_repository(repo_path: Path, expected_base_sha: str) -> RepoContext:
    """Inspect a local Click checkout and validate its pinned commit and metadata."""
    if expected_base_sha != BASE_COMMIT:
        raise ValueError(f"This factory targets Click 8.5.1 at {BASE_COMMIT}")
    repo_path = repo_path.resolve()
    if not (repo_path / ".git").exists():
        raise ValueError(f"{repo_path} is not a Git repository")

    head_sha = _run_git(repo_path, "rev-parse", "HEAD").stdout.strip()
    if head_sha != expected_base_sha:
        raise ValueError(
            f"Checkout HEAD {head_sha} does not match expected base SHA {expected_base_sha}"
        )

    status_out = _run_git(repo_path, "status", "--porcelain").stdout.strip()
    clean_status = status_out == ""

    upstream_proc = _run_git(repo_path, "rev-parse", "origin/main", check=False)
    upstream_head = upstream_proc.stdout.strip() if upstream_proc.returncode == 0 else None

    pyproject_path = repo_path / "pyproject.toml"
    meta = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    project = meta.get("project", {})
    license_val = project.get("license", "BSD-3-Clause")
    if isinstance(license_val, dict):
        license_id = str(license_val.get("text", "BSD-3-Clause"))
    else:
        license_id = str(license_val)

    symbol_locations = _scan_python_symbols(repo_path)
    collected_regressions = _collect_ast_test_nodes(
        repo_path,
        [
            "tests/test_options.py",
            "tests/test_arguments.py",
            "tests/test_commands.py",
            "tests/test_basic.py",
            "tests/test_formatting.py",
            "tests/test_shell_completion.py",
            "tests/test_termui.py",
            "tests/test_utils/test_prompt.py",
            "tests/test_types/test_Choice.py",
        ],
    )

    return RepoContext(
        repo_path=repo_path,
        base_commit=head_sha,
        upstream_head=upstream_head,
        project_name=str(project.get("name", "click")),
        project_version=str(project.get("version", "8.5.1")),
        license_id=license_id,
        requires_python=str(project.get("requires-python", ">=3.10")),
        symbol_locations=symbol_locations,
        collected_regressions=collected_regressions,
        clean_status=clean_status,
    )
