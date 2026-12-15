# Click Coding Task Factory (Innodata Track 1)

[Track 1 assessment and reproduction steps](docs/TRACK1.md) · [Watch the walkthrough](docs/walkthrough.mp4) · [Results and test IDs](docs/track1-results.json) · [Earlier audit](docs/UPGRADE.md)

Choose **Compose task** in the workbench to combine an input, transformation and validation rule. Generate a package, inspect the tests, disable a rule to see a failing case and export the ZIP. Live runs use local pytest. The CLI runs fresh Docker trials.

The default five families cover different parts of Click. A second mode supports 30 combinations of sequence rules. The [December 15 evaluation](docs/TRACK1.md) covers both modes. The initial workbench shows the bundled batch in `runs/judge-final`. The Git checkout retains the December 6 archive there. A submission ZIP carries the batch selected at export time.

Automated benchmark-task factory and interactive evaluator workbench targeting a pinned clean checkout of Pallets `click` (`8.5.1`, commit [`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`](https://github.com/pallets/click/tree/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1)).

- **Zero-dependency core factory ([`factory/`](factory/)):** Runs strictly on Python `>=3.11` stdlib (`dependencies = []`), inspects Click via AST, synthesizes novel feature tasks in isolated Git worktrees (`--provider local`), exports LF-safe Harbor `0.25.0` packages, and grades isolated `nop` (`0.0`) vs. `oracle` (`1.0`) Linux Docker trials.
- **Interactive web workbench ([`app/`](app/)):** Optional `[web]` layer (`fastapi`, `uvicorn`) exposing a zero-CDN engineering UI, live SSE pipeline streaming, AST/novelty inspection, downloadable Harbor `.zip` bundles, negative-control mutation demos, and offline audit verification across all 5 delivered tasks.
- **Container & CI/CD ready:** Hardened non-root [`Dockerfile`](Dockerfile) (port `7860`, shallow dual-fetch of `pallets/click` into `/opt/click`) with GitHub Actions checks ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) and optional Hugging Face Spaces sync ([`.github/workflows/deploy-hf.yml`](.github/workflows/deploy-hf.yml)).

---

## System Architecture

```mermaid
flowchart TB
  subgraph Client["Evaluator Browser Client"]
    UI["Zero-CDN Workbench UI (app/static/index.html)"]
  end

  subgraph Web["Web Service Layer (Optional .[web])"]
    API["FastAPI Server (app/server.py): REST, SSE, /docs, Rate Limit 6/60s"]
    RUN["Runner Service (app/runner.py): _WORKTREE_LOCK, ZIP Export, Mutation Control"]
  end

  subgraph Core["Zero-Dep Core Factory (factory/)"]
    CLI["CLI Entrypoint (factory/cli.py): generate / validate"]
    INS["Repo Inspector (factory/repo_inspector.py): AST Symbols, Regression IDs, git grep"]
    SYN["Synthesizer, families and composer: 5 feature families and 30 rule combinations"]
    PKG["Harbor Packager (factory/packager.py): LF Bundle + score_results.py"]
    HRB["Harbor Runner (factory/harbor_runner.py) + Scorer (factory/scorer.py)"]
    LLM["Model Client (factory/model_client.py): local-ast or HTTPS Gemini/OpenAI"]
  end

  subgraph Targets["Inputs, Containers & Audited Artifacts"]
    CLK["Pinned Click 8.5.1 Git Clone (/opt/click or ../click @ cf19179e)"]
    DKR["Harbor 0.25.0 Linux Docker Containers (nop=0.0 / oracle=1.0)"]
    FINAL["Delivered Portfolio (runs/judge-final/: 5 Packages, 10 Trial XMLs)"]
  end

  UI -->|"GET /health, /api/portfolio, POST /api/*, SSE /api/generate/stream"| API
  API --> RUN
  RUN -->|"Reads relative batch-index.json"| FINAL
  RUN -->|"Live inspection, worktree synthesis & mutations"| INS
  RUN --> SYN
  RUN --> PKG
  RUN --> HRB
  CLI --> INS
  CLI --> SYN
  CLI --> PKG
  CLI --> HRB
  SYN --> LLM
  INS -->|"Read-only AST + git grep origin/main"| CLK
  SYN -->|"git worktree add --detach + pytest"| CLK
  HRB -->|"harbor run nop / oracle"| DKR
  HRB -->|"static check + JUnit XML audit"| FINAL
```

### Core Pipeline Flow

```mermaid
flowchart LR
  A["1. repo_inspector (Click AST & Novelty)"] --> B["2. synthesizer (Detached Worktree Patch & Tests)"]
  B --> C["3. packager (LF Harbor Bundle + score_results.py)"]
  C --> D["4. harbor_runner (Docker nop & oracle)"]
  D --> E["5. scorer (JUnit Integrity 0.0 / 1.0)"]
```

### Repository & Module Architecture

| Path | Role | Key Components & Responsibilities |
|---|---|---|
| [`factory/`](factory/) | Core benchmark factory (0 runtime deps) | [`cli.py`](factory/cli.py) (`generate`, `validate`), [`specs.py`](factory/specs.py) (frozen data models), [`repo_inspector.py`](factory/repo_inspector.py) (AST symbol/test indexing + upstream `git grep` novelty), [`families.py`](factory/families.py) (5 Click feature families + AST patchers), [`synthesizer.py`](factory/synthesizer.py) (worktree precheck/patch/diff), [`packager.py`](factory/packager.py) (LF bundle writer), [`harbor_runner.py`](factory/harbor_runner.py) (static SHA-256 + Harbor runner), [`scorer.py`](factory/scorer.py) (shared host/container JUnit XML grader), [`model_client.py`](factory/model_client.py) (`local-ast` + HTTPS header-only LLM hooks) |
| [`app/`](app/) | FastAPI evaluator workbench (`[web]`) | [`server.py`](app/server.py) (FastAPI routes, lifespan caches, per-IP `6 req / 60s` sliding limiter, SSE `/api/generate/stream`, `^[a-f0-9]{32}$` ZIP downloads), [`runner.py`](app/runner.py) (single-process `_WORKTREE_LOCK`, FIFO download dir capped at 20 ZIPs, 5 deterministic mutation negative controls, offline batch reconciliation), [`static/index.html`](app/static/index.html) (local CSS, JavaScript and SVG assets) |
| [`tools/`](tools/) | Standalone verification & build helpers | [`check_batch.py`](tools/check_batch.py) (Harbor `Task` + raw XML verification), [`check_package.py`](tools/check_package.py) (stdlib package/LF/digest audit), [`render_results.py`](tools/render_results.py) (Markdown table generator), [`build_delivery.py`](tools/build_delivery.py) (reproducible ZIP archive builder) |
| [`tests/`](tests/) | Automated test suite | [`test_factory.py`](tests/test_factory.py), [`test_scorer.py`](tests/test_scorer.py), [`test_verifier.py`](tests/test_verifier.py), [`test_web.py`](tests/test_web.py) |
| [`runs/`](runs/) | Graded Harbor portfolios | [`runs/judge-final/`](runs/judge-final/) (canonical 5 accepted packages + 10 raw Docker trials), [`runs/step03-batch-20261205-2210/`](runs/step03-batch-20261205-2210/) (archived initial baseline) |
| [`evidence/`](evidence/) | Immutable audit trail (`step-01`..`step-05`) | Raw logs, fingerprints (`source-identity.json`), baseline vs. final diffs, mutation logs |
| [`docs/`](docs/) | Architecture, audit & judge docs | [`VERIFICATION-REPORT.md`](docs/VERIFICATION-REPORT.md), [`AUDIT.md`](docs/AUDIT.md), [`PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md), [`Participant-Guide.pdf`](docs/Participant-Guide.pdf) |
| [`.github/workflows/`](.github/workflows/) | CI & Space sync | [`ci.yml`](.github/workflows/ci.yml) (`ruff`, `mypy`, `pytest`, 5-package verify), [`deploy-hf.yml`](.github/workflows/deploy-hf.yml) (optional HF Spaces Docker deploy on `main`) |
| Root configs | Packaging & container build | [`pyproject.toml`](pyproject.toml), [`Dockerfile`](Dockerfile), [`.dockerignore`](.dockerignore), [`.env.example`](.env.example), [`.editorconfig`](.editorconfig), [`.gitattributes`](.gitattributes) |

---

## Web Workbench API & UI Endpoints ([`app/server.py`](app/server.py))

| Method & Route | Purpose | Notes |
|---|---|---|
| `GET /` | Evaluator Web UI | Zero-CDN [`app/static/index.html`](app/static/index.html) cached at startup |
| `GET /docs` | Interactive OpenAPI / Swagger UI | Auto-generated FastAPI schema docs |
| `GET /health` | Startup & Click repo status | Lightweight JSON (`status`, `git_sha`, `base_commit`, `click_repo_ready`, `judge_final_packages`) |
| `GET /api/recipes` | Composable features | Lists all 30 allowed combinations and IDs |
| `GET /api/portfolio` | Delivered 5-task summary | Reads relative POSIX paths from `runs/judge-final/batch-index.json` (zero host paths) |
| `POST /api/verify-batch` | Offline 5-package / 10-XML audit | Runs `check_static_package`, `parse_junit_outcomes`, and `compute_reward` without Docker |
| `POST /api/inspect-repo` | Live Click `8.5.1` AST & novelty scan | Parses Click AST symbols, indexes native tests, checks `origin/main` novelty |
| `POST /api/generate` | Single-task live synthesis + grade | JSON `{"task_id": "..."}`; rate-limited (`6/60s`, `429`), locked (`409`), exports Harbor `.zip` |
| `GET /api/generate/stream` | Live 5-stage SSE pipeline | `stage` (`worktree` → `base_pytest` → `patch` → `patched_pytest` → `zip_ready`) + `result` / `error` |
| `GET /api/download/{download_id}` | Download exported Harbor `.zip` | Validated via `^[a-f0-9]{32}$` and path-containment check |
| `POST /api/mutation-demo` | Negative-control mutation check | Requires a valid failing feature test, clean regressions and pytest exit 1 |

---

## Quickstart & Verification

For the full setup, follow the [Windows instructions](#fresh-clone-cli--harbor-setup-windows-powershell) or [POSIX instructions](#fresh-clone-setup-posix-shell) below. Run from this source checkout with an editable installation. The web server reads the archived batch alongside the source.

The service accepts six actions per minute per client across generation, mutation, inspection and verification. Use one worker. The Docker command ignores forwarded addresses, so people behind a shared proxy may share a budget. ZIP downloads expire on restart or eviction after 20 exports.

### 1. Run Quality Gates & Offline Batch Verification

```powershell
# Run lint, formatting, strict mypy type checking, and the tests across factory + app
python -m ruff check factory app tests tools
python -m ruff format --check factory app tests tools
python -m mypy factory app tests
python -m pytest tests -v

# Reconcile all 5 delivered packages and 10 raw Harbor JUnit/JSON trials (no Docker build needed)
.\.venvs\harbor\Scripts\python.exe .\tools\check_batch.py .\runs\judge-final\batch-index.json

# Run stdlib-only static layout + SHA-256 check on any single package
python .\tools\check_package.py .\runs\judge-final\packages\click-mutex-option-groups
```

### 2. Run the Interactive Web Workbench Locally

Requires `pip install -e ".[web]"` (or `--group dev`) and a pinned clean Click clone (`../click` or `INNO_CLICK_REPO`):

```powershell
# Start local FastAPI server on http://127.0.0.1:7860
python -m uvicorn app.server:app --host 127.0.0.1 --port 7860 --workers 1 --no-proxy-headers
```

Open `http://127.0.0.1:7860` in a browser (or `http://127.0.0.1:7860/docs` for Swagger UI).

### 3. Build & Run via Production [`Dockerfile`](Dockerfile) (Port `7860`)

The image creates non-root `user` (UID `1000`), shallow-fetches pinned `pallets/click` (`cf19179e...`) plus `origin/main` into `/opt/click`, installs `pytest==9.2.0` + editable Click + `.[web]`, and exposes port `7860`:

```powershell
$sha = (git rev-parse --short HEAD).Trim()
docker build --build-arg GIT_SHA=$sha -t innodaa-web-check .
docker run --rm -d -p 7860:7860 --name innodaa-web innodaa-web-check
```

```sh
# POSIX shell equivalent
docker build --build-arg GIT_SHA="$(git rev-parse --short HEAD)" -t innodaa-web-check .
docker run --rm -d -p 7860:7860 --name innodaa-web innodaa-web-check
```

*(Optional automated deploy: [`.github/workflows/deploy-hf.yml`](.github/workflows/deploy-hf.yml) runs lint/type/tests on `push` to `main` and pushes a staged Docker Space bundle if `secrets.HF_TOKEN` and `vars.HF_SPACE_ID` are configured; otherwise it skips Space sync cleanly.)*

---

## Historical portfolio in the Git checkout (December 6)

Verified offline and via Harbor `0.25.0` Linux Docker containers ([`runs/judge-final/batch-index.json`](runs/judge-final/batch-index.json); see [Verification Report](docs/VERIFICATION-REPORT.md)):

| Task Package | New Behavior | Feature Tests (`nop` / `oracle`) | Regression Tests | `nop` Reward | `oracle` Reward |
|---|---|---:|---:|---:|---:|
| [`click-mutex-option-groups`](runs/judge-final/packages/click-mutex-option-groups/instruction.md) | Mutually exclusive & required option groups (`Option`, `Command.parse_args`) | `0/9` / `9/9` | `5/5` | [0.0](runs/judge-final/harbor/click-mutex-option-groups/nop/2026-12-06__10-12-35/click-mutex-option-groups__qtUFxNZ/result.json) | [1.0](runs/judge-final/harbor/click-mutex-option-groups/oracle/2026-12-06__10-13-38/click-mutex-option-groups__gsqnGdn/result.json) |
| [`click-prompt-retry-limit`](runs/judge-final/packages/click-prompt-retry-limit/instruction.md) | Opt-in `max_attempts` retry budget for `click.prompt` | `0/5` / `5/5` | `5/5` | [0.0](runs/judge-final/harbor/click-prompt-retry-limit/nop/2026-12-06__10-14-44/click-prompt-retry-limit__piZ9ZYH/result.json) | [1.0](runs/judge-final/harbor/click-prompt-retry-limit/oracle/2026-12-06__10-15-37/click-prompt-retry-limit__kZfRqnm/result.json) |
| [`click-group-help-sections`](runs/judge-final/packages/click-group-help-sections/instruction.md) | Ordered command sections with aligned descriptions in `Group --help` | `0/4` / `4/4` | `5/5` | [0.0](runs/judge-final/harbor/click-group-help-sections/nop/2026-12-06__10-16-50/click-group-help-sections__CKpaJgX/result.json) | [1.0](runs/judge-final/harbor/click-group-help-sections/oracle/2026-12-06__10-17-49/click-group-help-sections__TcdASD6/result.json) |
| [`click-completion-ranking`](runs/judge-final/packages/click-completion-ranking/instruction.md) | Priority-ranked `CompletionItem` sorting in `ShellComplete` | `0/4` / `4/4` | `5/5` | [0.0](runs/judge-final/harbor/click-completion-ranking/nop/2026-12-06__10-18-55/click-completion-ranking__SGeB4CY/result.json) | [1.0](runs/judge-final/harbor/click-completion-ranking/oracle/2026-12-06__10-19-51/click-completion-ranking__C6Kjcan/result.json) |
| [`click-choice-aliases`](runs/judge-final/packages/click-choice-aliases/instruction.md) | Alias-to-canonical normalization & collision checks in `click.Choice` | `0/4` / `4/4` | `6/6` | [0.0](runs/judge-final/harbor/click-choice-aliases/nop/2026-12-06__10-21-19/click-choice-aliases__rsbbGd2/result.json) | [1.0](runs/judge-final/harbor/click-choice-aliases/oracle/2026-12-06__10-22-18/click-choice-aliases__MYvo5tP/result.json) |

- **Files from the bundled batch** [instruction.md](runs/judge-final/packages/click-prompt-retry-limit/instruction.md) · [feature.patch](runs/judge-final/packages/click-prompt-retry-limit/solution/feature.patch) · [test_prompt_retry_limit.py](runs/judge-final/packages/click-prompt-retry-limit/tests/test_prompt_retry_limit.py)

> [!IMPORTANT]
> Running `check_batch.py` or `POST /api/verify-batch` against `runs/judge-final/batch-index.json` validates the **archived** verified Docker/Harbor outcomes on disk. Running `python -m factory generate` / `validate` or clicking live workbench actions executes **new** AST synthesis, worktree `pytest`, or fresh Docker containers.

---

## Fresh-Clone CLI & Harbor Setup (Windows PowerShell)

All paths below assume you cloned this repository (`innodaa/`) alongside a clean sibling `click` clone at `..\click`.

### Tested Host Environment
- **OS & Shell:** Windows 11 (`10.0.26300`, 64-bit), Windows PowerShell `5.1` (POSIX recipe below)
- **Python:** `3.14.3` (`requires-python >= 3.11` for factory; `>= 3.10` for Click `8.5.1`; `harbor==0.25.0` needs Python `>= 3.12`)
- **Git & Docker:** Git `2.49.0+`, Docker Engine `29.10.1+` with Compose and Linux containers (`desktop-linux`)
- **Harbor & Mode:** `harbor==0.25.0`, deterministic `--provider local` (`local-ast` mode; runtime API keys **N/A** for delivered batch)

### 1. Acquire Pinned Click Input and Check Docker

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
& $clickPy -m pip install "pip>=26.2"
Push-Location "..\click"
& $clickPy -m pip install -e "." --group tests
& $clickPy -m pytest
Pop-Location

# Isolated Harbor 0.25.0 + factory + dev/web tooling environment
python -m venv ".\.venvs\harbor"
$harborPy = (Resolve-Path ".\.venvs\harbor\Scripts\python.exe").Path
& $harborPy -m pip install "pip>=26.2"
& $harborPy -m pip install "harbor==0.25.0"
& $harborPy -m pip install -e ".[web]" --group dev
& ".\.venvs\harbor\Scripts\harbor.exe" --version
```

### 3. Verify Repo Checks & Final Batch

```powershell
# Unit & web tests, lint, formatting, and static type checks across factory + app + tests + tools
& $harborPy -m pytest tests -v
& $harborPy -m ruff check factory app tests tools
& $harborPy -m ruff format --check factory app tests tools
& $harborPy -m mypy factory app tests

# Verify delivered final batch (5 package identities, 10 raw JUnit/Harbor trials)
& $harborPy ".\tools\check_batch.py" ".\runs\judge-final\batch-index.json"

# Static layout/digest check on a single exported package (stdlib Python 3.11+)
& $harborPy ".\tools\check_package.py" ".\runs\judge-final\packages\click-mutex-option-groups"
```

Example output for the original December 6 batch. New builds add one feature check per family. See [current results](docs/TRACK1.md).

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

## Fresh CLI Generation & Harbor Docker Validation Commands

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
- **Optional specification review** `--provider auto` checks `GEMINI_API_KEY`, `GOOGLE_API_KEY`, or `OPENAI_API_KEY` and falls back to `local-ast`; `--provider local` forces deterministic offline synthesis (`--no-run-harbor` skips Docker grading during dry generation). The default is local. Export credentials in the shell only for an explicit external review. The CLI does not load `.env` files.

---

## Fresh-Clone Setup (POSIX Shell)

Run in `bash`/`sh` from the repository root with Git, Python `3.12+` (`python3`), `pip >= 26.2`, and Docker with Compose running Linux containers (verified on Windows 11 + Linux Docker containers; native POSIX host setup aligns with `.github/workflows/ci.yml` and `Dockerfile`):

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

"$click_py" -m pip install "pip>=26.2"
(cd "../click" && "$click_py" -m pip install -e "." --group tests && "$click_py" -m pytest)

"$harbor_py" -m pip install "pip>=26.2"
"$harbor_py" -m pip install "harbor==0.25.0"
"$harbor_py" -m pip install -e ".[web]" --group dev
".venvs/harbor/bin/harbor" --version

"$harbor_py" -m pytest tests -v
"$harbor_py" -m ruff check factory app tests tools
"$harbor_py" -m ruff format --check factory app tests tools
"$harbor_py" -m mypy factory app tests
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
- [Technical Explanation](TECHNICAL-EXPLANATION.md) · [Verification Report](docs/VERIFICATION-REPORT.md) · [Audit & Hardening Addendum](docs/AUDIT.md) · [Project Context](docs/PROJECT_CONTEXT.md) · [Participant Guide](docs/Participant-Guide.pdf)
- Historical Initial Baseline Archive: [Click Baseline Default Suite](evidence/step-01/20261205-114800/logs/05-click-pytest-default.log) · [Initial Mutex Mutation Log](evidence/step-02/20261205-2056/logs/07-negative-control-mutation.log) · [Initial Baseline Batch Index](evidence/step-03/20261205-2210/batch-index.json) ([runs/step03-batch-20261205-2210](runs/step03-batch-20261205-2210)) · [Prompt Retry Mutation Log](evidence/step-03/20261205-2210/logs/05-negative-control-prompt-retry.log)
