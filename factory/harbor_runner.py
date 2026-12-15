"""Harbor 0.25.x validation runner and static package checker."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import time
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from factory.scorer import compute_reward, load_manifest_ids, parse_junit_outcomes


@dataclass(frozen=True)
class TrialOutcome:
    """Captured result from a single Harbor nop or oracle run."""

    agent: str
    command: list[str]
    returncode: int
    wall_sec: float
    jobs_dir: str
    job_result_path: str | None
    trial_dir: str | None
    trial_result_path: str | None
    reward: float | None
    outcome_summary_path: str | None
    outcome_summary: dict[str, Any] | None
    pytest_log_path: str | None
    oracle_log_path: str | None
    stdout_tail: str
    stderr_tail: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize trial outcome to JSON-compatible dict."""
        return asdict(self)


def harbor_checksum(folder: Path) -> str:
    """Harbor 0.25 dirhash for our plain task folders. Reject links and include every file."""
    entries = []
    for path in folder.iterdir():
        if path.is_symlink() or path.resolve().parent != folder.resolve():
            raise ValueError("Linked package entries are not supported")
        if path.is_dir():
            content = "dirhash:" + harbor_checksum(path)
        else:
            content = "data:" + hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append(f"{content}\0name:{path.name}")
    return hashlib.sha256("\0\0".join(sorted(entries)).encode()).hexdigest()


def trial_matches_manifest(trial: TrialOutcome, task_dir: Path) -> bool:
    """Accept only a completed role with matching official reward and raw pytest results."""
    if trial.returncode or not trial.trial_result_path or not trial.outcome_summary:
        return False
    result_path = Path(trial.trial_result_path)
    record = json.loads(result_path.read_text(encoding="utf-8"))
    oracle = trial.agent == "oracle"
    official = ((record.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    if (
        trial.agent not in ("nop", "oracle")
        or not record.get("finished_at")
        or record.get("task_checksum") != harbor_checksum(task_dir)
        or record.get("task_name") != task_dir.name
        or (record.get("agent_info") or {}).get("name") != trial.agent
        or record.get("exception_info")
        or any(s.get("exception_info") for s in record.get("step_results") or [])
        or type(official) not in (int, float)
        or official != float(oracle)
        or trial.reward != official
    ):
        return False
    features = load_manifest_ids(task_dir / "tests/fail_to_pass.json")
    regressions = load_manifest_ids(task_dir / "tests/pass_to_pass.json")
    xml = result_path.parent / "verifier/step3-combined.xml"
    if not xml.is_file():
        xml = result_path.parent / "verifier/pytest-results.xml"
    if not xml.is_file():
        return False
    observed = parse_junit_outcomes(xml, features + regressions)
    score = compute_reward(features, regressions, *observed)
    return (
        score.valid
        and score.regression_failed == 0
        and score.feature_passed == (len(features) if oracle else 0)
        and score.to_dict() == trial.outcome_summary
        and score.reward == official
    )


def check_static_package(task_dir: Path, expected_base_sha: str | None = None) -> dict[str, Any]:
    """Validate package layout, LF line endings, manifests, and compute SHA-256 digest."""
    if task_dir.is_symlink():
        raise ValueError("Symlink package root")
    files = sorted(task_dir.rglob("*"), key=lambda p: p.relative_to(task_dir).as_posix())
    if any(p.is_symlink() or not p.resolve().is_relative_to(task_dir.resolve()) for p in files):
        raise ValueError("Symlinks are not allowed in packages")
    for rel in (
        "instruction.md",
        "task.toml",
        "environment/Dockerfile",
        "solution/solve.sh",
        "solution/feature.patch",
        "tests/score_results.py",
        "tests/test.sh",
    ):
        target = task_dir / rel
        if not target.is_file():
            raise ValueError(f"Missing required package file: {rel}")
        raw = target.read_bytes()
        if not raw.strip():
            raise ValueError(f"{rel}: empty file")
        if rel.endswith(".sh") and b"\r\n" in raw:
            raise ValueError(f"{rel}: must use LF endings")

    config = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    metadata = config.get("metadata", {})
    pins = [
        section["base_commit"]
        for section in (config, metadata)
        if isinstance(section, dict) and "base_commit" in section
    ]
    if not pins:
        raise ValueError("task.toml: missing base_commit")
    if any(
        not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{40}", pin) or pin != pins[0]
        for pin in pins
    ):
        raise ValueError("task.toml: invalid or conflicting base_commit")
    if expected_base_sha and any(pin != expected_base_sha for pin in pins):
        raise ValueError(f"task.toml: base_commit mismatch (expected {expected_base_sha})")

    f_ids = set(load_manifest_ids(task_dir / "tests" / "fail_to_pass.json"))
    p_ids = set(load_manifest_ids(task_dir / "tests" / "pass_to_pass.json"))
    if f_ids & p_ids:
        raise ValueError("fail_to_pass.json and pass_to_pass.json overlap")

    for selector in f_ids | p_ids:
        filename, sep, test = selector.partition("::")
        if (
            not sep
            or not test
            or not re.fullmatch(r"tests/(?:\w+/)*test_\w+\.py", filename)
            or "\n" in test
            or "\r" in test
        ):
            raise ValueError("Invalid pytest selector")
        if selector in f_ids and not (task_dir / filename).is_file():
            raise ValueError(f"Missing feature test: {filename}")

    digest = hashlib.sha256()
    for path in files:
        if path.is_file():
            rel_name = path.relative_to(task_dir).as_posix().encode("utf-8")
            digest.update(len(rel_name).to_bytes(8, "big") + rel_name)
            digest.update(hashlib.sha256(path.read_bytes()).digest())

    return {
        "content_sha256": digest.hexdigest(),
        "feature_ids": len(f_ids),
        "regression_ids": len(p_ids),
        "base_commit": pins[0],
    }


def resolve_harbor_bin(explicit_bin: Path | None = None) -> Path:
    """Find the Harbor 0.25.x executable."""
    if explicit_bin is not None:
        if not explicit_bin.is_file():
            raise FileNotFoundError(f"Harbor executable not found: {explicit_bin}")
        return explicit_bin

    repo_local = Path.cwd() / ".venvs" / "harbor" / "Scripts" / "harbor.exe"
    if repo_local.is_file():
        return repo_local

    posix_local = Path.cwd() / ".venvs" / "harbor" / "bin" / "harbor"
    if posix_local.is_file():
        return posix_local

    found = shutil.which("harbor")
    if found:
        return Path(found)

    raise FileNotFoundError(
        "Harbor executable not found. Pass --harbor-bin or install harbor==0.25.* in .venvs/harbor."
    )


def _locate_trial_artifacts(jobs_dir: Path) -> tuple[Path | None, Path | None, Path | None]:
    """Find job result.json, trial directory, and trial result.json under jobs_dir."""
    job_results = sorted(jobs_dir.glob("*/result.json"))
    job_result = job_results[-1] if job_results else None

    trial_results = sorted(jobs_dir.glob("*/*/result.json"))
    if trial_results:
        trial_result = trial_results[-1]
        return job_result, trial_result.parent, trial_result

    verifier_dirs = sorted(jobs_dir.glob("*/*/verifier"))
    if verifier_dirs:
        return job_result, verifier_dirs[-1].parent, None
    return job_result, None, None


def run_harbor_trial(
    task_dir: Path,
    agent: str,
    jobs_dir: Path,
    harbor_bin: Path,
) -> TrialOutcome:
    """Run one official Harbor trial (`nop` or `oracle`) and parse its outputs."""
    jobs_dir.mkdir(parents=True, exist_ok=False)
    cmd = [
        str(harbor_bin),
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(jobs_dir),
        "--no-delete",
        "-y",
    ]
    start = time.monotonic()
    proc = subprocess.run(
        cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    wall_sec = round(time.monotonic() - start, 2)

    job_result, trial_dir, trial_result = _locate_trial_artifacts(jobs_dir)
    reward: float | None = None
    outcome_summary: dict[str, Any] | None = None
    outcome_summary_path: Path | None = None
    pytest_log_path: Path | None = None
    oracle_log_path: Path | None = None

    if trial_dir is not None:
        reward_txt = trial_dir / "verifier" / "reward.txt"
        if reward_txt.is_file():
            raw = reward_txt.read_text(encoding="utf-8").strip()
            if raw:
                reward = float(raw)

        summary_candidate = trial_dir / "verifier" / "outcome-summary.json"
        if summary_candidate.is_file():
            outcome_summary_path = summary_candidate
            outcome_summary = json.loads(summary_candidate.read_text(encoding="utf-8"))

        pytest_candidate = trial_dir / "verifier" / "pytest-output.log"
        if pytest_candidate.is_file():
            pytest_log_path = pytest_candidate

        oracle_candidate = trial_dir / "agent" / "oracle.txt"
        if oracle_candidate.is_file():
            oracle_log_path = oracle_candidate

    if reward is None and trial_result is not None and trial_result.is_file():
        tr_data = json.loads(trial_result.read_text(encoding="utf-8"))
        vr = tr_data.get("verifier_result") or {}
        rewards = vr.get("rewards") or {}
        if "reward" in rewards and rewards["reward"] is not None:
            reward = float(rewards["reward"])

    return TrialOutcome(
        agent=agent,
        command=cmd,
        returncode=proc.returncode,
        wall_sec=wall_sec,
        jobs_dir=str(jobs_dir),
        job_result_path=str(job_result) if job_result else None,
        trial_dir=str(trial_dir) if trial_dir else None,
        trial_result_path=str(trial_result) if trial_result else None,
        reward=reward,
        outcome_summary_path=str(outcome_summary_path) if outcome_summary_path else None,
        outcome_summary=outcome_summary,
        pytest_log_path=str(pytest_log_path) if pytest_log_path else None,
        oracle_log_path=str(oracle_log_path) if oracle_log_path else None,
        stdout_tail="\n".join(proc.stdout.splitlines()[-40:]),
        stderr_tail="\n".join(proc.stderr.splitlines()[-40:]),
    )
