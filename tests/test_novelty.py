"""The generated manifest and family selection must use the same novelty scope."""

from dataclasses import replace
from pathlib import Path

import pytest

from factory import families
from factory.model_client import resolve_backend
from factory.specs import BASE_COMMIT, NoveltyCheck, RepoContext, SymbolLocation

CHOICE = next(f for f in families.FAMILY_DEFINITIONS if f.task_id == "click-choice-aliases")
TARGET = "src/click/types.py"


@pytest.fixture
def repo(tmp_path: Path) -> RepoContext:
    return RepoContext(
        repo_path=tmp_path,
        base_commit=BASE_COMMIT,
        upstream_head="b" * 40,
        project_name="click",
        project_version="8.5.1",
        license_id="BSD-3-Clause",
        requires_python=">=3.10",
        symbol_locations={
            key: SymbolLocation(TARGET, key, 1, 10) for key in CHOICE.required_symbols
        },
        collected_regressions=CHOICE.preferred_regressions,
        clean_status=True,
    )


def test_choice_preserves_out_of_scope_hits_without_rejecting_family(
    monkeypatch: pytest.MonkeyPatch, repo: RepoContext
) -> None:
    hits = NoveltyCheck(
        keywords=["aliases"],
        base_hits={"src/click/other.py": ["L7: aliases"]},
        upstream_sha=repo.upstream_head,
        upstream_hits={"aliases": ["CHANGES.md:1485:toggle aliases", TARGET + ".bak:1:aliases"]},
        changelog_hits=["CHANGES.md:L1441: toggle aliases"],
        is_novel=False,
        summary="Unscoped keyword match",
    )
    monkeypatch.setattr(families, "check_keyword_novelty", lambda *_args: hits)
    blueprint = families.build_blueprint_for_family(CHOICE, repo, resolve_backend("local"))
    decision = blueprint.novelty
    assert decision.is_novel
    assert "outside the target" in decision.summary
    assert decision.changelog_hits == hits.changelog_hits
    assert decision.upstream_hits == hits.upstream_hits
    assert decision.base_hits == hits.base_hits
    assert families.target_novelty_hits(CHOICE, decision) == ({}, {})


@pytest.mark.parametrize("upstream", [True, False])
def test_target_matches_block_both_decision_and_generation(
    monkeypatch: pytest.MonkeyPatch, repo: RepoContext, upstream: bool
) -> None:
    line = f"{TARGET}:2:aliases"
    hits = NoveltyCheck(
        keywords=["aliases"],
        base_hits={} if upstream else {TARGET: ["L2: aliases"]},
        upstream_sha=repo.upstream_head,
        upstream_hits={"aliases": ["CHANGES.md:1:aliases", line]} if upstream else {},
        changelog_hits=[],
        is_novel=False,
        summary="Unscoped keyword match",
    )
    monkeypatch.setattr(families, "check_keyword_novelty", lambda *_args: hits)
    decision = families.evaluate_family_novelty(CHOICE, repo)
    assert not decision.is_novel
    base, remote = families.target_novelty_hits(CHOICE, decision)
    assert base == hits.base_hits
    assert remote == ({"aliases": [line]} if upstream else {})
    with pytest.raises(RuntimeError, match="rejected"):
        families.build_blueprint_for_family(CHOICE, repo, resolve_backend("local"))


def test_no_upstream_cannot_establish_novelty(repo: RepoContext) -> None:
    missing = replace(repo, upstream_head=None)
    decision = families.evaluate_family_novelty(CHOICE, missing)
    assert not decision.is_novel
    assert "origin/main" in decision.summary
    with pytest.raises(ValueError, match="origin/main"):
        families.build_blueprint_for_family(CHOICE, missing, resolve_backend("local"))
