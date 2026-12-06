# Click Coding Task Factory (Innodata Track 1)

This project generates standalone feature-development task packages for AI coding agents from a pinned checkout of Pallets `click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Each generated Harbor `0.25.0` package contains a solver-facing `instruction.md`, a reference `solution/` patch, offline `pytest` feature and regression manifests, and a clean `environment/Dockerfile` that builds Click at the pinned commit. Harbor grades each package twice inside Docker: `nop` (untouched base, expected reward `0.0`) and `oracle` (reference patch applied, expected reward `1.0`).

For design details, end-to-end tracing, novelty checks, and mutation testing results, see [TECHNICAL-EXPLANATION.md](TECHNICAL-EXPLANATION.md).

---

## Route 1 · Inspect the Delivered Five-Package Batch

The accepted five-task run is stored in [runs/step03-batch-20261205-2210](runs/step03-batch-20261205-2210) with its portable evidence index at [evidence/step-03/20261205-2210/batch-index.json](evidence/step-03/20261205-2210/batch-index.json) and batch summary at [evidence/step-03/20261205-2210/STEP-03-REPORT.md](evidence/step-03/20261205-2210/STEP-03-REPORT.md).

- Start from a solver perspective with [click-prompt-retry-limit instruction.md](runs/step03-batch-20261205-2210/packages/click-prompt-retry-limit/instruction.md), then inspect its generated [feature.patch](runs/step03-batch-20261205-2210/packages/click-prompt-retry-limit/solution/feature.patch) and [test_prompt_retry_limit.py](runs/step03-batch-20261205-2210/packages/click-prompt-retry-limit/tests/test_prompt_retry_limit.py).
- Verify all five exported packages, their Harbor checksums, and all ten raw JUnit XML trial logs using the installed Harbor Python interpreter from the repository root:

```powershell
& ".\.venvs\harbor\Scripts\python.exe" ".\.agents\skills\innodata-harbor-batch\scripts\check_batch.py" ".\evidence\step-03\20261205-2210\batch-index.json"
```

Expected output (exit code `0`):

```text
click-mutex-option-groups: 9 feature IDs, 5 regression IDs, nop=0, oracle=1
click-prompt-retry-limit: 5 feature IDs, 5 regression IDs, nop=0, oracle=1
click-group-help-sections: 4 feature IDs, 5 regression IDs, nop=0, oracle=1
click-completion-ranking: 4 feature IDs, 5 regression IDs, nop=0, oracle=1
click-choice-aliases: 4 feature IDs, 6 regression IDs, nop=0, oracle=1
Verified 5 package identities and 10 trial results against the test manifests.
```

You can also run the static layout/digest helper on any individual package (using Python `3.11+`):

```powershell
& ".\.venvs\harbor\Scripts\python.exe" ".\.agents\skills\innodata-harbor-pilot\scripts\check_package.py" ".\runs\step03-batch-20261205-2210\packages\click-mutex-option-groups"
```

> [!NOTE]
> `.gitignore` ignores scratch `runs/*` while explicitly keeping `runs/step02-pilot-20261205-2056/`, `runs/step03-batch-20261205-2210/`, and `runs/local-demo-20261205-2321/` tracked so every documentation link resolves cleanly in Git and on GitHub.

---

## Route 2 · Fresh Setup and Reproduction

### Tested Host Environment
- **OS & Shell:** Windows 11 (`10.0.26300`, 64-bit), Windows PowerShell `5.1`
- **Python:** `3.14.3` (`requires-python >= 3.11` for the factory; `>= 3.10` for Click `8.5.1`)
- **Git:** `2.49.0.windows.1`
- **Docker:** Docker Desktop `4.101.0` / Engine `29.10.1` (`desktop-linux` Linux container backend)
- **Harbor:** `0.25.0` (`harbor==0.25.*`, isolated from the target Click environment)
- **Generation Mode:** `local-ast` (deterministic AST repository analysis and detached Git worktree synthesis; external runtime API keys were not used and are **N/A** for the delivered batch).

> [!NOTE]
> On Windows, invoke virtual environment interpreters explicitly (`.\.venvs\harbor\Scripts\python.exe` or `python -m ...`) rather than the `python3` Windows Store alias, and always quote paths when your workspace directory contains spaces.

### 1. Acquire Pinned Click Input and Check Docker
From the workspace root (assuming a clean sibling directory `..\click` does not already exist):

```powershell
git clone https://github.com/pallets/click.git "..\click"
git -C "..\click" checkout --detach cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
git -C "..\click" rev-parse "8.5.1^{commit}"
git -C "..\click" rev-parse HEAD
git -C "..\click" status --porcelain
docker info
docker compose version
```

`git -C "..\click" rev-parse HEAD` must output `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, `git status --porcelain` must be empty, and `docker info` must exit `0` with a Linux container engine.

### 2. Create Separate Virtual Environments (Factory/Harbor vs. Target Click)
Keep the Harbor CLI environment separate from the target Click test environment:

```powershell
# Isolated Click 8.5.1 baseline environment
python -m venv ".\.venvs\click"
$clickPy = (Resolve-Path ".\.venvs\click\Scripts\python.exe").Path
& $clickPy -m pip install "pip>=25.1"
Push-Location "..\click"
& $clickPy -m pip install -e "." --group tests
& $clickPy -m pytest
Pop-Location

# Isolated Harbor 0.25.x + factory environment (with dev tools: pytest, ruff, mypy)
python -m venv ".\.venvs\harbor"
$harborPy = (Resolve-Path ".\.venvs\harbor\Scripts\python.exe").Path
& $harborPy -m pip install "pip>=25.1"
& $harborPy -m pip install "harbor==0.25.0"
& $harborPy -m pip install -e "." --group dev
& ".\.venvs\harbor\Scripts\harbor.exe" --version
& $harborPy -m pytest tests -v
& $harborPy -m ruff check .
& $harborPy -m ruff format --check .
& $harborPy -m mypy factory tests
```

> [!TIP]
> The `factory` package uses only the Python standard library (`pyproject.toml` lists zero external runtime dependencies). Installing `-e "." --group dev` into `.venvs\harbor` installs the editable `factory` package along with `pytest`, `ruff`, and `mypy`.

---

## Generate and Validate Commands

All generation runs require a **fresh, empty output directory** (`--out`). By default, `python -m factory generate` synthesizes each task in a detached Git worktree, runs static checks, and immediately runs official Harbor `nop` and `oracle` Docker grading (`--run-harbor` is enabled by default; pass `--no-run-harbor` to skip Docker grading during generation).

### Single-Task Smoke Run (`--count 1`)
```powershell
& ".\.venvs\harbor\Scripts\python.exe" -m factory generate --repo "..\click" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 1 --out ".\runs\judge-pilot"
```

### Full Five-Task Batch Run (`--count 5`)
```powershell
& ".\.venvs\harbor\Scripts\python.exe" -m factory generate --repo "..\click" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 5 --out ".\runs\judge-batch"
```

- **Harbor binary discovery:** The factory resolves Harbor from `--harbor-bin`, then `.\.venvs\harbor\Scripts\harbor.exe` (or `./.venvs/harbor/bin/harbor` on POSIX), and finally `harbor` on `PATH`.
- **Optional runtime LLM mode:** `--provider auto` checks `GEMINI_API_KEY`, `GOOGLE_API_KEY`, or `OPENAI_API_KEY` in the environment and otherwise uses deterministic `local-ast` (`--provider local` forces offline mode). Copy `.env.example` to `.env` only locally if needed; never commit API keys.
- **Expected output:** Prints JSON containing `"accepted_count": 5`, per-task `"status": "ACCEPTED"`, `"content_sha256"`, `feature_ids`, and `regression_ids`, and exits `0`. Generated outputs live under `.\runs\judge-batch\packages\<task_id>`, per-attempt records under `.\runs\judge-batch\attempts\`, raw Harbor trials under `.\runs\judge-batch\harbor\<task_id>\(nop|oracle)\`, and summary files at `.\runs\judge-batch\run_manifest.json` and `.\runs\judge-batch\batch-index.json`.

### Offline Re-Validation of an Exported Task (`validate`)
```powershell
& ".\.venvs\harbor\Scripts\python.exe" -m factory validate --task ".\runs\judge-batch\packages\click-mutex-option-groups" --out ".\runs\judge-validate-smoke"
```

This runs static package checks plus fresh `harbor run ... -a nop` and `harbor run ... -a oracle` trials without calling any model, writing `.\runs\judge-validate-smoke\validate_report.json` (`nop_reward = 0.0`, `oracle_reward = 1.0`).

---

## POSIX Setup and Equivalent Commands

Run these commands in a POSIX shell (`sh` / `bash`) from the repository root with Git, Python `3.12+` (`python3`), `pip >= 25.1`, Docker with Compose, and a running Linux container engine (untested on a native POSIX host; verified on Windows 11 with Docker Desktop Linux containers):

```sh
set -e
pin=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
git clone https://github.com/pallets/click.git "../click"
git -C "../click" checkout --detach "$pin"
test "$(git -C "../click" rev-parse HEAD)" = "$pin"
test "$(git -C "../click" rev-parse '8.5.1^{commit}')" = "$pin"
test -z "$(git -C "../click" status --porcelain)"
docker info
docker compose version

python3 -m venv ".venvs/click"
python3 -m venv ".venvs/harbor"
click_py="$PWD/.venvs/click/bin/python"
harbor_py="$PWD/.venvs/harbor/bin/python"

"$click_py" -m pip install "pip>=25.1"
(cd "../click" && "$click_py" -m pip install -e "." --group tests && "$click_py" -m pytest)

"$harbor_py" -m pip install "pip>=25.1"
"$harbor_py" -m pip install "harbor==0.25.0"
"$harbor_py" -m pip install -e "." --group dev
".venvs/harbor/bin/harbor" --version
"$harbor_py" -m pytest tests -v
"$harbor_py" -m ruff check .
"$harbor_py" -m ruff format --check .
"$harbor_py" -m mypy factory tests

"$harbor_py" ".agents/skills/innodata-harbor-batch/scripts/check_batch.py" "evidence/step-03/20261205-2210/batch-index.json"
"$harbor_py" -m factory generate --repo "../click" --base "$pin" --provider local --count 1 --out "runs/judge-pilot"
"$harbor_py" -m factory generate --repo "../click" --base "$pin" --provider local --count 5 --out "runs/judge-batch"
"$harbor_py" ".agents/skills/innodata-harbor-batch/scripts/check_batch.py" "runs/judge-batch/batch-index.json"
"$harbor_py" -m factory validate --task "runs/judge-batch/packages/click-mutex-option-groups" --out "runs/judge-validate-smoke"
```

---

## Package Layout & Diagnostics

Each exported package (`<task_dir>/`) follows the Harbor `0.25.0` specification:

- `instruction.md`: Self-contained solver prompt with public API signatures, CLI example, edge cases, and preservation rules (only file exposed to evaluated agents).
- `task.toml`: Harbor `schema_version = "1.4"` config with `[metadata]` (`task_id`, `repo`, `base_commit`, `license = "BSD-3-Clause"`).
- `environment/Dockerfile`: Builds `python:3.12-slim` with `git`, clones `pallets/click` at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, and installs Click editable (`pip install --no-deps -e /app`) alongside `pytest==9.2.0` (`solution/` and `tests/` are excluded from the image).
- `solution/solve.sh` + `solution/feature.patch`: LF-encoded patch and runner applying changes to `/app` and verifying `click.__file__` resolves to `/app/src/click/__init__.py`.
- `tests/test.sh`, `tests/score_results.py`, `tests/test_*.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`: LF-encoded verifier runner producing `/logs/verifier/step3-combined.xml`, `/logs/verifier/outcome-summary.json`, and `/logs/verifier/reward.txt`.

### Common Failure Checks
- **Docker daemon unreachable:** Ensure Docker Desktop is running with Linux containers (`docker info` exits `0`).
- **CRLF line endings on Windows:** `check_package.py` rejects CRLF in `.sh` runners; [.gitattributes](.gitattributes) and `factory/packager.py` enforce LF (`\n`).
- **Null reward or import mismatch:** Check `<trial_dir>/verifier/test-stdout.txt` for `IMPORTED_CLICK: /app/src/click/__init__.py` and verify `<trial_dir>/result.json` has `"exception_info": null`.

---

## Kit Specifications & Track 1 Reference Docs

- [Technical Explanation](TECHNICAL-EXPLANATION.md) — End-to-end trace, novelty checks, scoring, mutation control, limitations, and tool disclosure.
- [Participant Guide (Official Spec)](Innodata-Track1-Antigravity-Kit/track1-kit/Participant-Guide.pdf) · [Requirements](Innodata-Track1-Antigravity-Kit/track1-kit/REQUIREMENTS.md) · [Architecture](Innodata-Track1-Antigravity-Kit/track1-kit/ARCHITECTURE.md) · [Build Checklist](Innodata-Track1-Antigravity-Kit/track1-kit/BUILD-CHECKLIST.md) · [Codex Review Prompt](Innodata-Track1-Antigravity-Kit/track1-kit/CODEX-REVIEW.md)
- Evidence reports: [Step 1](evidence/step-01/20261205-114800/STEP-01-REPORT.md) · [Step 2 (Pilot)](evidence/step-02/20261205-2056/STEP-02-REPORT.md) · [Step 3 (Batch)](evidence/step-03/20261205-2210/STEP-03-REPORT.md)
