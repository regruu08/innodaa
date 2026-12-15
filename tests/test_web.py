"""Automated tests for the FastAPI web workbench and service layer."""

from __future__ import annotations

import json
import shutil
import subprocess
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import runner, server


@pytest.fixture(autouse=True)
def _reset_rate_limit_buckets() -> None:
    with server._RATE_LOCK:
        server._RATE_BUCKETS.clear()


def test_root_health_and_portfolio_without_local_paths() -> None:
    """Serve UI HTML, lightweight health JSON, and 5 clean portfolio entries."""
    with TestClient(server.app) as client:
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert "Click Coding Task Factory" in root_resp.text

        health_resp = client.get("/health")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        assert health_data["status"] == "ok"
        assert health_data["base_commit"] == runner.BASE_COMMIT
        assert health_data["judge_final_packages"] == 5

        port_resp = client.get("/api/portfolio")
        assert port_resp.status_code == 200
        portfolio = port_resp.json()
        assert portfolio["task_count"] == 5
        serialized = json.dumps(portfolio)
        assert "C:\\\\" not in serialized
        assert "Users\\\\" not in serialized


def test_verify_batch_passes_offline_across_all_five_packages() -> None:
    """Reconcile all 5 packages and 10 raw JUnit XML trials without harbor CLI."""
    with TestClient(server.app) as client:
        resp = client.post("/api/verify-batch")
        assert resp.status_code == 200
        data = resp.json()
        assert data["verified"] is True
        assert data["verified_packages"] == 5
        assert data["verified_trials"] == 10
        assert len(data["packages"]) == 5


def test_rejects_invalid_task_id_and_unsafe_download_ids() -> None:
    """Reject unknown task IDs and non-hex/traversal download paths cleanly."""
    with TestClient(server.app) as client:
        bad_gen = client.post("/api/generate", json={"task_id": "invalid-family"})
        assert bad_gen.status_code in (400, 422)

        bad_stream = client.get("/api/generate/stream", params={"task_id": "invalid-family"})
        assert bad_stream.status_code == 400

        trav = client.get("/api/download/../../etc/passwd")
        assert trav.status_code in (404, 422)

        bad_hex = client.get("/api/download/not-a-32-hex-token")
        assert bad_hex.status_code == 422

        missing = client.get("/api/download/" + ("a" * 32))
        assert missing.status_code == 404


def test_rate_limit_and_busy_lock_responses(monkeypatch: pytest.MonkeyPatch) -> None:
    """Return 409 when locked and 429 after exceeding per-IP live execution limit."""
    with TestClient(server.app) as client:

        def _busy(_task_id: str) -> dict[str, Any]:
            raise runner.RunnerBusyError("Busy")

        monkeypatch.setattr(runner, "run_mutation_control", _busy)
        busy_resp = client.post("/api/mutation-demo", json={"task_id": "click-prompt-retry-limit"})
        assert busy_resp.status_code == 409

        for _ in range(5):
            r = client.post("/api/mutation-demo", json={"task_id": "click-prompt-retry-limit"})
            assert r.status_code == 409

        limited = client.post("/api/mutation-demo", json={"task_id": "click-prompt-retry-limit"})
        assert limited.status_code == 429


def test_live_inspect_generate_download_and_mutation_with_local_click() -> None:
    """Exercise live Click 8.5.1 inspection, worktree generation, ZIP export, and mutation catch."""
    click_repo = runner.resolve_click_repo()
    if not (click_repo / ".git").exists():
        pytest.skip(f"Local Click repository not available at {click_repo}")

    with TestClient(server.app) as client:
        inspect_resp = client.post("/api/inspect-repo")
        assert inspect_resp.status_code == 200
        insp = inspect_resp.json()
        assert insp["base_commit"] == runner.BASE_COMMIT
        assert insp["symbol_count"] > 0
        assert all(fam["is_target_novel"] for fam in insp["families"])

        gen_resp = client.post("/api/generate", json={"task_id": "click-prompt-retry-limit"})
        assert gen_resp.status_code == 200
        gen = gen_resp.json()
        assert gen["nop_score"]["reward"] == 0.0
        assert gen["oracle_score"]["reward"] == 1.0
        assert len(gen["download_id"]) == 32
        assert str(Path.home()) not in gen["nop_stdout_tail"]

        zip_resp = client.get(f"/api/download/{gen['download_id']}")
        assert zip_resp.status_code == 200
        with zipfile.ZipFile(BytesIO(zip_resp.content), "r") as zf:
            names = set(zf.namelist())
            assert zf.getinfo("click-prompt-retry-limit/tests/test.sh").external_attr >> 16 & 0o111
        assert "click-prompt-retry-limit/instruction.md" in names
        assert "click-prompt-retry-limit/solution/feature.patch" in names
        assert "click-prompt-retry-limit/tests/score_results.py" in names

        mut_resp = client.post("/api/mutation-demo", json={"task_id": "click-prompt-retry-limit"})
        assert mut_resp.status_code == 200
        mut = mut_resp.json()
        assert mut["caught"] is True
        assert mut["score"]["reward"] < 1.0
        assert isinstance(Path(runner.DOWNLOAD_DIR), Path)

        with client.stream(
            "GET",
            "/api/generate/stream",
            params={"task_id": "click-prompt-retry-limit"},
        ) as stream_resp:
            assert stream_resp.status_code == 200
            stream_body = "".join(stream_resp.iter_text())
        assert "event: stage" in stream_body
        assert "event: result" in stream_body


def test_workbench_assets_and_foreign_run_requests() -> None:
    with TestClient(server.app) as client:
        html = client.get("/")
        assert "default-src 'self'" in html.headers["content-security-policy"]
        for file in ("workbench.js", "style.css", "assembly.svg", "mark.svg"):
            assert client.get("/static/" + file).status_code == 200
        assert (
            client.get("/api/generate/stream", headers={"sec-fetch-site": "cross-site"}).status_code
            == 403
        )


def test_inspection_and_audit_share_client_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "run_repo_inspection", lambda: {})
    with TestClient(server.app) as client:
        for i in range(6):
            assert (
                client.post("/api/inspect-repo", headers={"x-forwarded-for": str(i)}).status_code
                == 200
            )
        assert client.post("/api/verify-batch").status_code == 429
        assert len(server._RATE_BUCKETS) == 1


def test_error_hides_checkout_path(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing() -> None:
        raise FileNotFoundError("/private/path")

    monkeypatch.setattr(runner, "run_repo_inspection", missing)
    with TestClient(server.app) as client:
        resp = client.post("/api/inspect-repo")
        assert resp.status_code == 400 and "/private/path" not in resp.text


@pytest.mark.parametrize(
    "target", ["instruction.md", "outcome-summary.json", "reward.txt", "task_name"]
)
def test_archive_rejects_disagreement(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, target: str
) -> None:
    batch = tmp_path / "archive"
    row = json.loads((runner.JUDGE_FINAL_DIR / "batch-index.json").read_text())["tasks"][0]
    batch.mkdir()
    shutil.copyfile(runner.JUDGE_FINAL_DIR / "batch-index.json", batch / "batch-index.json")
    shutil.copytree(runner.JUDGE_FINAL_DIR / row["package"], batch / row["package"])
    result = batch / row["nop"]
    shutil.copytree((runner.JUDGE_FINAL_DIR / row["nop"]).parent, result.parent)
    monkeypatch.setattr(runner, "JUDGE_FINAL_DIR", batch)
    if target == "instruction.md":
        (batch / row["package"] / target).write_text("Different content")
    elif target == "task_name":
        result.write_text(json.dumps({**json.loads(result.read_text()), "task_name": "different"}))
    else:
        (result.parent / "verifier" / target).write_text("{}" if target.endswith(".json") else "1")
    with pytest.raises(ValueError, match="identity mismatch|Inconsistent"):
        runner.run_verify_batch()


@pytest.mark.parametrize(("rc", "result"), [(1, "<skipped/>"), (1, "<failure/>"), (3, "")])
def test_invalid_mutation_is_never_a_catch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rc: int, result: str
) -> None:
    xml = tmp_path / "test.xml"
    xml.write_text(
        '<testsuite><testcase classname="tests.test_f" name="test_f"><failure/></testcase>'
        f'<testcase classname="tests.test_r" name="test_r">{result}</testcase></testsuite>'
    )
    monkeypatch.setattr(
        subprocess, "run", lambda *_a, **_kw: subprocess.CompletedProcess([], rc, "", "")
    )
    with pytest.raises(RuntimeError, match="Invalid test execution"):
        runner._run_pytest_with_score(
            Path("python"), tmp_path, xml, ["tests/test_f.py::test_f"], ["tests/test_r.py::test_r"]
        )
