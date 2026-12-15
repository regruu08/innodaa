"""Offline unit tests for factory modules, security boundaries, and CLI gates."""

from __future__ import annotations

import json
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from factory import cli
from factory.harbor_runner import (
    TrialOutcome,
    check_static_package,
    harbor_checksum,
    trial_matches_manifest,
)
from factory.model_client import (
    GeneratorBackend,
    _post_json,
    optional_llm_review,
    resolve_backend,
)
from factory.packager import _render_score_results_py, _render_test_sh
from factory.repo_inspector import check_keyword_novelty
from factory.specs import FeatureBlueprint, NoveltyCheck, RepoContext, SynthesizedTask
from factory.synthesizer import synthesize_task


class _FakeHTTPResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def _write_minimal_package(task_dir: Path, base_sha: str = "a" * 40) -> None:
    (task_dir / "environment").mkdir(parents=True, exist_ok=True)
    (task_dir / "solution").mkdir(parents=True, exist_ok=True)
    (task_dir / "tests").mkdir(parents=True, exist_ok=True)

    (task_dir / "tests/test_f.py").write_text("def test_one(): pass", encoding="utf-8")
    (task_dir / "instruction.md").write_text("# Task\n", encoding="utf-8", newline="\n")
    (task_dir / "task.toml").write_text(
        f'schema_version = "1.4"\n[metadata]\nbase_commit = "{base_sha}"\n',
        encoding="utf-8",
        newline="\n",
    )
    (task_dir / "environment" / "Dockerfile").write_text(
        "FROM python:3.12-slim\n", encoding="utf-8", newline="\n"
    )
    (task_dir / "solution" / "solve.sh").write_text(
        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8", newline="\n"
    )
    (task_dir / "solution" / "feature.patch").write_text(
        "diff --git a/x b/x\n", encoding="utf-8", newline="\n"
    )
    (task_dir / "tests" / "test.sh").write_text(
        "#!/usr/bin/env bash\nexit 0\n", encoding="utf-8", newline="\n"
    )
    (task_dir / "tests" / "score_results.py").write_text(
        "print('ok')\n", encoding="utf-8", newline="\n"
    )
    (task_dir / "tests" / "fail_to_pass.json").write_text(
        json.dumps(["tests/test_f.py::test_one"]), encoding="utf-8", newline="\n"
    )
    (task_dir / "tests" / "pass_to_pass.json").write_text(
        json.dumps(["tests/test_r.py::test_base"]), encoding="utf-8", newline="\n"
    )


def test_model_client_resolve_and_gemini_header_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gemini API key must travel in x-goog-api-key header, never in URL query params."""
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(var, raising=False)

    assert resolve_backend("local").mode == "local-ast"
    assert resolve_backend("auto").mode == "local-ast"

    with pytest.raises(RuntimeError):
        resolve_backend("gemini")
    with pytest.raises(RuntimeError):
        resolve_backend("openai")
    with pytest.raises(ValueError):
        resolve_backend("unknown")
    with pytest.raises(ValueError):
        _post_json("http://insecure.invalid", b"{}", {})

    monkeypatch.setenv("GEMINI_API_KEY", "secret-gemini-value")
    assert resolve_backend().mode == "local-ast"
    backend = resolve_backend("auto")
    assert backend.mode == "gemini"

    captured: dict[str, Any] = {}

    def _fake_urlopen(req: urllib.request.Request, timeout: int = 45) -> _FakeHTTPResponse:
        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        assert "X-goog-api-key" not in req.headers
        captured["timeout"] = timeout
        return _FakeHTTPResponse({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    reply = optional_llm_review(backend, "hello")
    assert reply == "ok"
    assert "secret-gemini-value" not in captured["url"]
    assert "?key=" not in captured["url"]
    assert captured["headers"].get("X-goog-api-key") == "secret-gemini-value"


def test_check_static_package_requires_patch_and_scorer(tmp_path: Path) -> None:
    """Static check validates required artifacts, LF endings, and base SHA."""
    sha = "b" * 40
    pkg = tmp_path / "pkg"
    _write_minimal_package(pkg, base_sha=sha)
    info = check_static_package(pkg, expected_base_sha=sha)
    assert info["feature_ids"] == 1
    assert info["regression_ids"] == 1

    (pkg / "solution" / "feature.patch").unlink()
    with pytest.raises(ValueError, match="feature.patch"):
        check_static_package(pkg, expected_base_sha=sha)

    _write_minimal_package(pkg, base_sha=sha)
    (pkg / "tests" / "score_results.py").unlink()
    with pytest.raises(ValueError, match="score_results.py"):
        check_static_package(pkg, expected_base_sha=sha)

    _write_minimal_package(pkg, base_sha=sha)
    (pkg / "tests" / "test.sh").write_bytes(b"#!/usr/bin/env bash\r\nexit 0\r\n")
    with pytest.raises(ValueError, match="LF"):
        check_static_package(pkg, expected_base_sha=sha)


def test_trial_matches_manifest_validates_raw_xml_and_exceptions(tmp_path: Path) -> None:
    """Acceptance requires exit 0, no exceptions, matching metadata, and XML agreement."""
    pkg = tmp_path / "demo-task"
    _write_minimal_package(pkg)

    trial_dir = tmp_path / "trial"
    (trial_dir / "verifier").mkdir(parents=True)
    (trial_dir / "verifier" / "step3-combined.xml").write_text(
        "<testsuite>"
        '<testcase classname="tests.test_f" name="test_one"/>'
        '<testcase classname="tests.test_r" name="test_base"/>'
        "</testsuite>",
        encoding="utf-8",
    )
    summary = {
        "reward": 1.0,
        "valid": True,
        "feature_total": 1,
        "feature_passed": 1,
        "feature_failed": 0,
        "regression_total": 1,
        "regression_passed": 1,
        "regression_failed": 0,
        "invalid_reasons": [],
        "feature_outcomes": {"tests/test_f.py::test_one": "passed"},
        "regression_outcomes": {"tests/test_r.py::test_base": "passed"},
    }
    result_path = trial_dir / "result.json"
    result_payload: dict[str, Any] = {
        "finished_at": "2026-12-06T00:00:00Z",
        "task_name": "demo-task",
        "task_checksum": harbor_checksum(pkg),
        "agent_info": {"name": "oracle"},
        "exception_info": None,
        "step_results": [],
        "verifier_result": {"rewards": {"reward": 1.0}},
    }
    result_path.write_text(json.dumps(result_payload), encoding="utf-8")

    outcome = TrialOutcome(
        agent="oracle",
        command=["harbor", "run"],
        returncode=0,
        wall_sec=1.0,
        jobs_dir=str(tmp_path),
        job_result_path=None,
        trial_dir=str(trial_dir),
        trial_result_path=str(result_path),
        reward=1.0,
        outcome_summary_path=None,
        outcome_summary=summary,
        pytest_log_path=None,
        oracle_log_path=None,
        stdout_tail="",
        stderr_tail="",
    )
    assert trial_matches_manifest(outcome, pkg) is True

    result_payload["exception_info"] = "RuntimeError"
    result_path.write_text(json.dumps(result_payload), encoding="utf-8")
    assert trial_matches_manifest(outcome, pkg) is False


def test_check_keyword_novelty_does_not_truncate_upstream_before_filtering(
    tmp_path: Path,
) -> None:
    """Upstream hits past line 10 with SHA prefix must still surface target file matches."""
    repo = tmp_path / "repo"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "src" / "click" / "a_other.py").write_text("clean\n", encoding="utf-8")
    (repo / "src" / "click" / "z_target.py").write_text("clean\n", encoding="utf-8")

    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=repo, check=True, capture_output=True)

    # Add 12 hits in a_other.py and 1 hit in z_target.py on a later upstream commit.
    (repo / "src" / "click" / "a_other.py").write_text(
        "\n".join(["novel_sym = 1"] * 12) + "\n", encoding="utf-8"
    )
    (repo / "src" / "click" / "z_target.py").write_text("def novel_sym(): pass\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "upstream"], cwd=repo, check=True, capture_output=True)
    upstream_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()

    check = check_keyword_novelty(repo, ["novel_sym"], upstream_sha)
    assert any(
        line.startswith("src/click/z_target.py:") for line in check.upstream_hits["novel_sym"]
    )

    with pytest.raises(RuntimeError):
        check_keyword_novelty(repo, ["novel_sym"], "deadbeef" * 5)


def test_cli_validate_requires_empty_out_and_no_run_harbor_sets_null_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """_cmd_validate rejects populated dirs; --no-run-harbor reports accepted_count=None."""
    populated = tmp_path / "occupied"
    populated.mkdir()
    (populated / "stale.txt").write_text("stale", encoding="utf-8")

    rc = cli.main(["validate", "--task", str(tmp_path), "--out", str(populated)])
    assert rc == 2

    repo_ctx = RepoContext(
        repo_path=tmp_path,
        base_commit="c" * 40,
        upstream_head=None,
        project_name="click",
        project_version="8.5.1",
        license_id="BSD-3-Clause",
        requires_python=">=3.10",
        symbol_locations={},
        collected_regressions=[],
        clean_status=True,
    )
    bp = FeatureBlueprint(
        task_id="click-mutex-option-groups",
        dimension="dim",
        title="Title",
        summary="Summary",
        cli_example="cmd --json",
        expected_behavior="exp",
        edge_case="edge",
        preserved_behavior="pres",
        target_files=["src/click/core.py"],
        regression_targets=["tests/test_r.py::test_x"],
        requirement_to_tests={"REQ-1": ["tests/test_f.py::test_y"]},
        novelty=NoveltyCheck(["k"], {}, None, {}, [], True, "ok"),
    )
    synth = SynthesizedTask(
        blueprint=bp,
        instruction_md="# inst\n",
        patch_text="diff --git a/x b/x\n",
        feature_test_filename="test_mutex_groups.py",
        feature_test_code="def test_y(): pass\n",
        fail_to_pass_ids=["tests/test_mutex_groups.py::test_y"],
        pass_to_pass_ids=["tests/test_r.py::test_x"],
        precheck_base_passed=True,
        precheck_patched_passed=True,
    )
    out_gen = tmp_path / "gen-out"
    monkeypatch.setattr(cli, "inspect_repository", lambda _r, _b: repo_ctx)
    monkeypatch.setattr(cli, "select_portfolio", lambda _ctx, _c, _be: [bp])
    monkeypatch.setattr(cli, "synthesize_task", lambda *_a, **_kw: synth)
    monkeypatch.setattr(cli, "export_harbor_package", lambda _ctx, _s, pkgs: pkgs / bp.task_id)
    monkeypatch.setattr(
        cli,
        "check_static_package",
        lambda _dir, expected_base_sha=None: {
            "content_sha256": "0" * 64,
            "feature_ids": 1,
            "regression_ids": 1,
            "base_commit": expected_base_sha,
        },
    )

    gen_rc = cli.main(
        [
            "generate",
            "--repo",
            str(tmp_path),
            "--base",
            "c" * 40,
            "--count",
            "1",
            "--provider",
            "local",
            "--no-run-harbor",
            "--out",
            str(out_gen),
        ]
    )
    assert gen_rc == 0
    manifest = json.loads((out_gen / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["accepted_count"] is None

    with pytest.raises(ValueError, match="Unsupported backend mode"):
        synthesize_task(repo_ctx, bp, GeneratorBackend(mode="invalid", model_id="none"))


def test_packager_templates_stay_aligned_with_scorer() -> None:
    """Exported score_results.py matches factory/scorer.py and test.sh enforces strict exit."""
    scorer_src = Path("factory/scorer.py").read_text(encoding="utf-8")
    assert _render_score_results_py() == scorer_src
    test_sh = _render_test_sh("test_demo.py")
    assert "set -euo pipefail" in test_sh
    assert '(( PYTEST_RC <= 1 )) || exit "$PYTEST_RC"' in test_sh


def test_package_requires_real_feature_file_and_full_sha(tmp_path: Path) -> None:
    _write_minimal_package(tmp_path, base_sha="abcd")
    with pytest.raises(ValueError, match="base_commit"):
        check_static_package(tmp_path)
    _write_minimal_package(tmp_path)
    (tmp_path / "tests/test_f.py").unlink()
    with pytest.raises(ValueError, match="Missing feature test"):
        check_static_package(tmp_path)
