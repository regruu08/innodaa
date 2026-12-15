"""Composition properties and regressions from the independent judge review."""

from __future__ import annotations

import ast
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import runner, server
from factory.composer import GUARDS, RECIPES, SOURCE, compose_batch
from factory.families import FAMILY_DEFINITIONS, render_family_tests
from factory.repo_inspector import inspect_repository
from factory.specs import BASE_COMMIT


def test_all_seeds_cover_product_and_change_behavior() -> None:
    assert len(RECIPES) == 30
    assert {compose_batch(1, i)[0].task_id for i in range(30)} == set(RECIPES)
    for seed in range(30):
        batch = compose_batch(5, seed)
        assert {c.guard for c in batch} == set(GUARDS)
        assert batch == compose_batch(5, seed + 30)
        assert len({c.tests() for c in batch}) == 5
    with pytest.raises(ValueError):
        compose_batch(6, 0)


def test_requirements_match_generated_tests() -> None:
    for f in FAMILY_DEFINITIONS:
        name, code = render_family_tests(f.task_id)
        actual = {
            f"tests/{name}::{n.name}"
            for n in ast.parse(code).body
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
        }
        assert actual == {node for group in f.requirement_to_tests.values() for node in group}
        assert all(f.requirement_to_tests.values())


def test_30_distinct_implementations_on_real_source(tmp_path: Path) -> None:
    repo = runner.resolve_click_repo()
    if not (repo / ".git").exists():
        pytest.skip("Needs clean pinned Click")
    ctx = inspect_repository(repo, BASE_COMMIT)
    target = tmp_path / SOURCE
    target.parent.mkdir(parents=True)
    seen = set()
    for recipe in RECIPES.values():
        shutil.copyfile(repo / SOURCE, target)
        recipe.apply(tmp_path)
        patch = target.read_text(encoding="utf-8")
        assert recipe.switch in patch and recipe.guard in patch
        assert patch not in seen
        seen.add(patch)
        family = recipe.family(ctx)
        assert len(family.preferred_regressions) == 5
        rendered = ast.parse(recipe.tests())
        assert {
            f"tests/{recipe.filename}::{node.name}"
            for node in rendered.body
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        } == {i for tests in family.requirement_to_tests.values() for i in tests}


def test_catalogue_is_finite_and_closed() -> None:
    with TestClient(server.app) as client:
        recipes = client.get("/api/recipes").json()
        assert {r["task_id"] for r in recipes} == set(RECIPES)
        assert (
            client.get(
                "/api/generate/stream", params={"task_id": "click-argument-arbitrary-max-total"}
            ).status_code
            == 400
        )


def test_wrong_checkout_never_reports_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("INNO_CLICK_REPO", str(tmp_path))
    health = runner.get_health_info()
    assert not health["click_repo_ready"]
    assert str(tmp_path) not in health["setup_issue"]
