"""Harbor 0.25.0 task package writer with strict LF line-ending safety."""

from __future__ import annotations

import json
from pathlib import Path

from factory.specs import RepoContext, SynthesizedTask


def _write_lf(path: Path, text: str) -> None:
    """Write UTF-8 text using Unix LF line endings regardless of host OS."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n")
    if normalized and not normalized.endswith("\n"):
        normalized += "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(normalized)


def _render_task_toml(repo_ctx: RepoContext, task_id: str) -> str:
    """Render Harbor 0.25.0 task.toml aligned with cli/template-task/task.toml."""
    return f'''schema_version = "1.4"

[metadata]
task_id = "{task_id}"
repo = "https://github.com/pallets/click"
repository = "pallets/click"
base_commit = "{repo_ctx.base_commit}"
license = "{repo_ctx.license_id}"

[verifier]
timeout_sec = 900.0

[agent]
timeout_sec = 900.0

[environment]
build_timeout_sec = 600.0
'''


def _render_dockerfile(repo_ctx: RepoContext) -> str:
    """Render clean Dockerfile pinning Click at base_commit with offline pytest deps."""
    return f"""FROM python:3.12-slim

RUN apt-get update \\
    && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone https://github.com/pallets/click.git /app \\
    && git -C /app checkout --detach {repo_ctx.base_commit}

RUN pip install --no-cache-dir flit-core pytest==9.2.0 \\
    && pip install --no-cache-dir --no-build-isolation --no-deps -e /app
"""


def _render_solve_sh() -> str:
    """Render Harbor Oracle script applying /solution/feature.patch inside /app."""
    return """#!/usr/bin/env bash
set -euo pipefail

cd /app
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PATCH_FILE="${SCRIPT_DIR}/feature.patch"

if [ ! -f "${PATCH_FILE}" ]; then
  echo "Missing patch file: ${PATCH_FILE}" >&2
  exit 1
fi

git apply --check "${PATCH_FILE}"
git apply "${PATCH_FILE}"
git status --short

python3 - <<'PY'
import click
print("IMPORTED_CLICK:", click.__file__)
assert click.__file__.startswith("/app/src/click/"), f"Unexpected click path: {click.__file__}"
PY
"""


def _render_score_results_py() -> str:
    """Render standalone verifier scorer matching factory/scorer.py rules inside container."""
    return Path(__file__).with_name("scorer.py").read_text(encoding="utf-8")


def _render_test_sh(feature_test_filename: str) -> str:
    """Render Harbor Verifier test.sh that stages feature tests and writes reward.txt."""
    return f"""#!/usr/bin/env bash
set -euo pipefail

mkdir -p /logs/verifier
cd /app

cp "/tests/{feature_test_filename}" "/app/tests/{feature_test_filename}"

echo "=== VERIFIER CLICK IMPORT CHECK ==="
python3 - <<'PY'
import click
print("IMPORTED_CLICK:", click.__file__)
assert click.__file__.startswith("/app/src/click/"), f"Unexpected click path: {{click.__file__}}"
PY

python3 - <<'PY' > /logs/verifier/selected-nodes.txt
import json
from pathlib import Path
f_ids = json.loads(Path("/tests/fail_to_pass.json").read_text(encoding="utf-8"))
p_ids = json.loads(Path("/tests/pass_to_pass.json").read_text(encoding="utf-8"))
for nid in [*f_ids, *p_ids]:
    print(nid)
PY
mapfile -t NODE_IDS < /logs/verifier/selected-nodes.txt
(( ${{#NODE_IDS[@]}} > 0 ))

set +e
python3 -m pytest -v -rA --junitxml=/logs/verifier/step3-combined.xml "${{NODE_IDS[@]}}" 2>&1 | tee /logs/verifier/pytest-output.log
pipeline_status=("${{PIPESTATUS[@]}}")
PYTEST_RC=${{pipeline_status[0]}}
(( pipeline_status[1] == 0 )) || exit 1
set -e

echo "PYTEST_EXIT_CODE=${{PYTEST_RC}}"
(( PYTEST_RC <= 1 )) || exit "$PYTEST_RC"
python3 /tests/score_results.py
"""


def export_harbor_package(
    repo_ctx: RepoContext,
    task: SynthesizedTask,
    output_dir: Path,
) -> Path:
    """Export a complete Harbor 0.25.0 task directory at output_dir/<task_id>."""
    task_dir = output_dir / task.blueprint.task_id
    task_dir.mkdir(parents=True, exist_ok=False)

    _write_lf(task_dir / "instruction.md", task.instruction_md)
    _write_lf(task_dir / "task.toml", _render_task_toml(repo_ctx, task.blueprint.task_id))
    _write_lf(task_dir / "environment" / "Dockerfile", _render_dockerfile(repo_ctx))
    _write_lf(task_dir / "solution" / "solve.sh", _render_solve_sh())
    _write_lf(task_dir / "solution" / "feature.patch", task.patch_text)
    _write_lf(task_dir / "tests" / "test.sh", _render_test_sh(task.feature_test_filename))
    _write_lf(task_dir / "tests" / "score_results.py", _render_score_results_py())
    _write_lf(task_dir / "tests" / task.feature_test_filename, task.feature_test_code)
    _write_lf(
        task_dir / "tests" / "fail_to_pass.json",
        json.dumps(task.fail_to_pass_ids, indent=2),
    )
    _write_lf(
        task_dir / "tests" / "pass_to_pass.json",
        json.dumps(task.pass_to_pass_ids, indent=2),
    )
    return task_dir
