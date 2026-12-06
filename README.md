# Click Coding Task Factory (Innodata Track 1)

Automated benchmark-task factory that inspects a pinned clean checkout of Pallets `click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and synthesizes standalone Harbor `0.25.0` feature-development packages in isolated Git worktrees.
The core factory (`factory/`) has **zero external runtime dependencies** (`dependencies = []`, standard library Python `>=3.11`) and separates deterministic `local-ast` generation (`--provider local`) from optional hardened HTTPS LLM hooks in [`factory/model_client.py`](factory/model_client.py).
Each exported package bundles a self-contained solver prompt (`instruction.md`), an isolated Docker build (`environment/Dockerfile`), a unified reference patch (`solution/feature.patch`), and standalone `pytest` verification graded via Harbor `nop` (`0.0`) and `oracle` (`1.0`) container runs.

---

## 30-Second Judge Quickstart

```mermaid
flowchart LR
  A["1. repo_inspector (Click AST & Novelty)"] --> B["2. synthesizer (Worktree Patch & Tests)"]
  B --> C["3. packager (Harbor LF Bundle)"]
  C --> D["4. harbor_runner (Docker nop & oracle)"]
  D --> E["5. scorer (JUnit Integrity 0.0 / 1.0)"]
```

### Delivered Portfolio (`runs/judge-final/packages/`)

Verified offline and via Harbor `0.25.0` Linux Docker containers ([runs/judge-final/batch-index.json](runs/judge-final/batch-index.json); see [Verification Report](docs/VERIFICATION-REPORT.md)):

| Task Package | New Behavior | Feature Tests (`nop` / `oracle`) | Regression Tests | `nop` Reward | `oracle` Reward |
|---|---|---:|---:|---:|---:|
| [`click-mutex-option-groups`](runs/judge-final/packages/click-mutex-option-groups/instruction.md) | Mutually exclusive & required option groups (`Option`, `Command.parse_args`) | `0/9` / `9/9` | `5/5` | [0.0](runs/judge-final/harbor/click-mutex-option-groups/nop/2026-12-06__10-12-35/click-mutex-option-groups__qtUFxNZ/result.json) | [1.0](runs/judge-final/harbor/click-mutex-option-groups/oracle/2026-12-06__10-13-38/click-mutex-option-groups__gsqnGdn/result.json) |
| [`click-prompt-retry-limit`](runs/judge-final/packages/click-prompt-retry-limit/instruction.md) | Opt-in `max_attempts` retry budget for `click.prompt` | `0/5` / `5/5` | `5/5` | [0.0](runs/judge-final/harbor/click-prompt-retry-limit/nop/2026-12-06__10-14-44/click-prompt-retry-limit__piZ9ZYH/result.json) | [1.0](runs/judge-final/harbor/click-prompt-retry-limit/oracle/2026-12-06__10-15-37/click-prompt-retry-limit__kZfRqnm/result.json) |
| [`click-group-help-sections`](runs/judge-final/packages/click-group-help-sections/instruction.md) | Ordered command sections with aligned descriptions in `Group --help` | `0/4` / `4/4` | `5/5` | [0.0](runs/judge-final/harbor/click-group-help-sections/nop/2026-12-06__10-16-50/click-group-help-sections__CKpaJgX/result.json) | [1.0](runs/judge-final/harbor/click-group-help-sections/oracle/2026-12-06__10-17-49/click-group-help-sections__TcdASD6/result.json) |
| [`click-completion-ranking`](runs/judge-final/packages/click-completion-ranking/instruction.md) | Priority-ranked `CompletionItem` sorting in `ShellComplete` | `0/4` / `4/4` | `5/5` | [0.0](runs/judge-final/harbor/click-completion-ranking/nop/2026-12-06__10-18-55/click-completion-ranking__SGeB4CY/result.json) | [1.0](runs/judge-final/harbor/click-completion-ranking/oracle/2026-12-06__10-19-51/click-completion-ranking__C6Kjcan/result.json) |
| [`click-choice-aliases`](runs/judge-final/packages/click-choice-aliases/instruction.md) | Alias-to-canonical normalization & collision checks in `click.Choice` | `0/4` / `4/4` | `6/6` | [0.0](runs/judge-final/harbor/click-choice-aliases/nop/2026-12-06__10-21-19/click-choice-aliases__rsbbGd2/result.json) | [1.0](runs/judge-final/harbor/click-choice-aliases/oracle/2026-12-06__10-22-18/click-choice-aliases__MYvo5tP/result.json) |

### Run Tests & Verify the Delivered Batch (After Setup Below)

```powershell
# Run factory unit tests, lint, formatting, and static type checks
& ".\.venvs\harbor\Scripts\python.exe" -m pytest tests -v
& ".\.venvs\harbor\Scripts\python.exe" -m ruff check .
& ".\.venvs\harbor\Scripts\python.exe" -m ruff format --check .
& ".\.venvs\harbor\Scripts\python.exe" -m mypy factory tests

# Verify all 5 delivered packages and 10 raw Harbor XML/JSON trials (runs offline, no Docker build needed)
& ".\.venvs\harbor\Scripts\python.exe" ".\tools\check_batch.py" ".\runs\judge-final\batch-index.json"
```

- **Sample Final Task Files:** [instruction.md](runs/judge-final/packages/click-prompt-retry-limit/instruction.md) · [feature.patch](runs/judge-final/packages/click-prompt-retry-limit/solution/feature.patch) · [test_prompt_retry_limit.py](runs/judge-final/packages/click-prompt-retry-limit/tests/test_prompt_retry_limit.py)
- **Core Documentation:** [Technical Explanation](TECHNICAL-EXPLANATION.md) · [Verification Report](docs/VERIFICATION-REPORT.md) · [Security & Hardening Addendum](docs/AUDIT.md) · [Participant Guide](docs/Participant-Guide.pdf)

> [!IMPORTANT]
> Running `check_batch.py` against `runs/judge-final/batch-index.json` validates the **archived** verified Docker/Harbor outcomes on disk. Running `python -m factory generate` or `validate` executes **new** local synthesis and fresh Docker containers into a new `--out` directory.

---

## Fresh-Clone Setup (Windows PowerShell)

All paths below assume you cloned this repository into a normal directory (such as `innodaa/`) alongside a clean sibling `click` clone at `..\click`.

### Tested Host Environment
- **OS & Shell:** Windows 11 (`10.0.26300`, 64-bit), Windows PowerShell `5.1` (POSIX commands below for Linux/macOS)
- **Python:** `3.14.3` (`requires-python >= 3.11` for factory; `>= 3.10` for Click `8.5.1`; `harbor==0.25.0` needs Python `>= 3.12`)
- **Git & Docker:** Git `2.49.0+`, Docker Engine `29.10.1+` with Compose and Linux containers (`desktop-linux`)
- **Harbor & Mode:** `harbor==0.25.0`, deterministic `--provider local` (`local-ast` mode; runtime API keys **N/A** for delivered batch)

### 1. Acquire Pinned Click Input and Check Docker

From the repository root (assuming `..\click` does not already exist):

```powershell
git clone https://github.com/pallets/click.git "..\click"
git -C "..\click" checkout --detach cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
git -C "..\click" rev-parse "8.5.1^{commit}"
git -C "..\click" rev-parse HEAD
git -C "..\click" status --porcelain
docker info
docker compose version
```

`rev-parse HEAD` must print `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, `status --porcelain` must be empty, and `docker info` must exit `0` with a Linux container engine.

### 2. Install Isolated Virtual Environments

Keep the target Click test environment separate from the Harbor/factory environment:

```powershell
# Isolated Click 8.5.1 baseline environment
python -m venv ".\.venvs\click"
$clickPy = (Resolve-Path ".\.venvs\click\Scripts\python.exe").Path
& $clickPy -m pip install "pip>=25.1"
Push-Location "..\click"
& $clickPy -m pip install -e "." --group tests
& $clickPy -m pytest
Pop-Location

# Isolated Harbor 0.25.0 + factory environment (with dev tools: pytest, ruff, mypy)
python -m venv ".\.venvs\harbor"
$harborPy = (Resolve-Path ".\.venvs\harbor\Scripts\python.exe").Path
& $harborPy -m pip install "pip>=25.1"
& $harborPy -m pip install "harbor==0.25.0"
& $harborPy -m pip install -e "." --group dev
& ".\.venvs\harbor\Scripts\harbor.exe" --version
```

### 3. Verify Repo Checks & Final Batch

```powershell
# Factory unit tests, lint, formatting, and static type checks
& $harborPy -m pytest tests -v
& $harborPy -m ruff check .
& $harborPy -m ruff format --check .
& $harborPy -m mypy factory tests

# Verify delivered final batch (5 package identities, 10 raw JUnit/Harbor trials)
& $harborPy ".\tools\check_batch.py" ".\runs\judge-final\batch-index.json"

# Static layout/digest check on a single exported package (stdlib Python 3.11+)
& $harborPy ".\tools\check_package.py" ".\runs\judge-final\packages\click-mutex-option-groups"
```

Expected output of `check_batch.py` (exit code `0`):

```text
click-mutex-option-groups: 9 feature IDs, 5 regression IDs, nop=0, oracle=1
click-prompt-retry-limit: 5 feature IDs, 5 regression IDs, nop=0, oracle=1
click-group-help-sections: 4 feature IDs, 5 regression IDs, nop=0, oracle=1
click-completion-ranking: 4 feature IDs, 5 regression IDs, nop=0, oracle=1
click-choice-aliases: 4 feature IDs, 6 regression IDs, nop=0, oracle=1
Verified 5 package identities and 10 trial results against the test manifests.
```

> [!NOTE]
> `.gitignore` ignores transient `runs/*` while keeping `runs/judge-final/` and historical `runs/step03-batch-20261205-2210/` tracked so every judge and baseline comparison link resolves in a fresh clone.

---

## Fresh Generation & Docker Validation Commands

All generation and validation runs require a **fresh, empty output directory** (`--out`).

```powershell
# Generate and Docker-grade 1 fresh task (--provider local)
& $harborPy -m factory generate --repo "..\click" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 1 --out ".\runs\fresh-pilot"

# Generate and Docker-grade all 5 fresh tasks (--provider local)
& $harborPy -m factory generate --repo "..\click" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 5 --out ".\runs\fresh-batch"

# Verify the newly generated 5-task index
& $harborPy ".\tools\check_batch.py" ".\runs\fresh-batch\batch-index.json"

# Independently re-grade one exported package without calling any generator model
& $harborPy -m factory validate --task ".\runs\judge-final\packages\click-mutex-option-groups" --out ".\runs\fresh-validate-smoke"
```

- **Harbor discovery:** Resolved from `--harbor-bin`, then `.\.venvs\harbor\Scripts\harbor.exe` (`./.venvs/harbor/bin/harbor` on POSIX), then `harbor` on `PATH`.
- **Optional runtime model backends:** `--provider auto` checks `GEMINI_API_KEY`, `GOOGLE_API_KEY`, or `OPENAI_API_KEY` and falls back to `local-ast`; `--provider local` forces deterministic offline synthesis (`--no-run-harbor` skips Docker grading during dry generation). Copy `.env.example` to `.env` locally only if testing external backends; never commit keys.

---

## Fresh-Clone Setup (POSIX Shell)

Run in `bash`/`sh` from the repository root with Git, Python `3.12+` (`python3`), `pip >= 25.1`, and Docker with Compose running Linux containers (verified on Windows 11 + Linux Docker containers; native POSIX host execution untested):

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
"$harbor_py" "tools/check_batch.py" "runs/judge-final/batch-index.json"

"$harbor_py" -m factory generate --repo "../click" --base "$pin" --provider local --count 1 --out "runs/fresh-pilot"
"$harbor_py" -m factory generate --repo "../click" --base "$pin" --provider local --count 5 --out "runs/fresh-batch"
"$harbor_py" "tools/check_batch.py" "runs/fresh-batch/batch-index.json"
"$harbor_py" -m factory validate --task "runs/judge-final/packages/click-mutex-option-groups" --out "runs/fresh-validate-smoke"
```

---

## Package Layout & Reference Docs

Each package under `runs/judge-final/packages/<task_id>/` contains:
- `instruction.md`: Self-contained solver prompt (only file exposed to evaluated coding agents).
- `task.toml`: Harbor `schema_version = "1.4"` config (`repo`, pinned `base_commit`, `license = "BSD-3-Clause"`).
- `environment/Dockerfile`: `python:3.12-slim` + `git`, detached Click `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, editable Click + `pytest==9.2.0` (`solution/` and `tests/` excluded).
- `solution/solve.sh` + `solution/feature.patch`: LF patch applying cleanly to `/app` with `/app/src/click/__init__.py` import assertion.
- `tests/test.sh`, `tests/score_results.py`, `tests/test_*.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`: LF verifier outputting `/logs/verifier/step3-combined.xml`, `outcome-summary.json`, and `reward.txt`.

**Reference Docs & Archived History:**
- [Technical Explanation](TECHNICAL-EXPLANATION.md) · [Verification Report](docs/VERIFICATION-REPORT.md) · [Security & Integrity Addendum](docs/AUDIT.md) · [Participant Guide](docs/Participant-Guide.pdf)
- Historical Initial Baseline Archive: [Click Baseline Default Suite](evidence/step-01/20261205-114800/logs/05-click-pytest-default.log) · [Initial Mutex Mutation Log](evidence/step-02/20261205-2056/logs/07-negative-control-mutation.log) · [Initial Baseline Batch Index](evidence/step-03/20261205-2210/batch-index.json) ([runs/step03-batch-20261205-2210](runs/step03-batch-20261205-2210)) · [Prompt Retry Mutation Log](evidence/step-03/20261205-2210/logs/05-negative-control-prompt-retry.log)
