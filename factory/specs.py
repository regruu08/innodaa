"""Typed specifications and evidence models for the Track 1 task factory."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


@dataclass(frozen=True)
class SymbolLocation:
    """AST location of a discovered class or method in the target repository."""

    file_path: str
    symbol: str
    start_line: int
    end_line: int


@dataclass(frozen=True)
class NoveltyCheck:
    """Recorded check showing a candidate feature does not exist at base or upstream."""

    keywords: list[str]
    base_hits: dict[str, list[str]]
    upstream_sha: str | None
    upstream_hits: dict[str, list[str]]
    changelog_hits: list[str]
    is_novel: bool
    summary: str


@dataclass(frozen=True)
class RepoContext:
    """Inspected repository facts collected before synthesis."""

    repo_path: Path
    base_commit: str
    upstream_head: str | None
    project_name: str
    project_version: str
    license_id: str
    requires_python: str
    symbol_locations: dict[str, SymbolLocation]
    collected_regressions: list[str]
    clean_status: bool


@dataclass(frozen=True)
class FeatureBlueprint:
    """Design specification for a single candidate feature task."""

    task_id: str
    dimension: str
    title: str
    summary: str
    cli_example: str
    expected_behavior: str
    edge_case: str
    preserved_behavior: str
    target_files: list[str]
    regression_targets: list[str]
    requirement_to_tests: dict[str, list[str]]
    novelty: NoveltyCheck


@dataclass
class SynthesizedTask:
    """Generated Harbor task artifacts produced from a detached Git worktree."""

    blueprint: FeatureBlueprint
    instruction_md: str
    patch_text: str
    feature_test_filename: str
    feature_test_code: str
    fail_to_pass_ids: list[str]
    pass_to_pass_ids: list[str]
    precheck_base_passed: bool
    precheck_patched_passed: bool
    warnings: list[str] = field(default_factory=list)


@dataclass
class AttemptRecord:
    """Structured record for a single generation or validation attempt."""

    attempt: int
    task_id: str
    dimension: str
    generation_mode: str
    model_id: str
    status: str
    reason: str
    package_dir: str | None = None
    content_sha256: str | None = None
    nop_reward: float | None = None
    oracle_reward: float | None = None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize record to a JSON-compatible dictionary."""
        return asdict(self)
