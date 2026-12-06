# Project Context
Filled in by the agent during setup and kept current. Read before every task.

## Overview
- Purpose: Automated Harbor `0.25.0` feature-task factory ("Click Coding Task Factory" for Innodata AI Hackathon Track 1) that inspects a pinned Pallets `click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) checkout, synthesizes standalone feature-development tasks in detached Git worktrees, exports Harbor task packages, and verifies them via Docker `nop` (`0.0`) and `oracle` (`1.0`) trials.
- Audience / users: Hackathon judges, independent auditors, and benchmark maintainers verifying or regenerating the 5-task Click portfolio.
- Deployment target and URL: GitHub repository `https://github.com/regruu08/innodaa.git`; runtime execution is local CLI + Docker Desktop Linux containers.

## Stack
- Language / framework / versions: Python `>=3.11` (tested on Python `3.14.3` host; `python:3.12-slim` in task Dockerfiles); zero external runtime dependencies in `pyproject.toml`; `harbor==0.25.0` and `pytest==9.2.0` (`.venvs/harbor`, `.venvs/click`, containers).
- Styling / UI: N/A (CLI tool and generated Markdown/TOML/shell/Python benchmark packages).
- Data / backend / auth: Local filesystem + Git CLI (`2.49.0.windows.1`) + Docker Engine (`29.10.1`, `desktop-linux`). Optional HTTP LLM review hooks (`urllib.request`) for Gemini (`x-goog-api-key` header) / OpenAI (`Bearer`) via env vars; primary verified pipeline runs deterministically in `local-ast` mode.
- Package manager and Python version: `pip` (`25.3` in `.venvs/harbor`) with `setuptools>=68` (`pyproject.toml`), `venv` isolation (`.venvs/click` and `.venvs/harbor`), `dev` group (`pytest>=8.0`, `ruff>=0.8`, `mypy>=1.11`).

## Commands (Windows PowerShell 5.1)
| Task | Command |
|------|---------|
| install (target Click env) | `python -m venv ".venvs/click"; Push-Location "..\click"; & "..\innodaa\.venvs\click\Scripts\python.exe" -m pip install -e "." --group tests; Pop-Location` |
| install (Harbor + factory env) | `python -m venv ".venvs/harbor"; & ".\.venvs\harbor\Scripts\python.exe" -m pip install "harbor==0.25.0" -e "." --group dev` |
| dev (generate 1 task) | `& ".\.venvs\harbor\Scripts\python.exe" -m factory generate --repo "..\click" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 1 --out ".\runs\<out>"` |
| lint | `& ".\.venvs\harbor\Scripts\python.exe" -m ruff check .` and `& ".\.venvs\harbor\Scripts\python.exe" -m ruff format --check .` |
| typecheck | `& ".\.venvs\harbor\Scripts\python.exe" -m mypy factory tests` |
| test (factory unit tests) | `& ".\.venvs\harbor\Scripts\python.exe" -m pytest tests -v` |
| test (saved 5-task batch audit) | `& ".\.venvs\harbor\Scripts\python.exe" ".\.agents\skills\innodata-harbor-batch\scripts\check_batch.py" ".\evidence\step-03\20261205-2210\batch-index.json"` |
| build (compile check) | `& ".\.venvs\harbor\Scripts\python.exe" -m compileall -q factory tests .agents` |
| verify (all gates, PowerShell) | `$py=".\.venvs\harbor\Scripts\python.exe"; & $py -m ruff check .; if ($LASTEXITCODE -eq 0) { & $py -m ruff format --check . }; if ($LASTEXITCODE -eq 0) { & $py -m mypy factory tests }; if ($LASTEXITCODE -eq 0) { & $py -m pytest tests -v }; if ($LASTEXITCODE -eq 0) { & $py ".\.agents\skills\innodata-harbor-batch\scripts\check_batch.py" ".\evidence\step-03\20261205-2210\batch-index.json" }` |

## Structure
- `factory/` — Task factory package (`cli.py`, `families.py`, `harbor_runner.py`, `model_client.py`, `packager.py`, `repo_inspector.py`, `scorer.py`, `specs.py`, `synthesizer.py`).
- `tests/` — Factory unit tests (`test_scorer.py`, `test_verifier.py`, `test_factory.py`).
- `runs/` — Scratch `runs/*` ignored by `.gitignore`, while `runs/step02-pilot-20261205-2056/`, `runs/step03-batch-20261205-2210/`, and `runs/local-demo-20261205-2321/` are explicitly tracked for documentation links.
- `evidence/` — Verification reports, raw logs, and portable `batch-index.json` manifests for Steps 1–4.
- `.agents/skills/` — Track 1 helper skills and verification scripts (`check_package.py`, `check_batch.py`, `render_results.py`).
- `.github/` — GitHub Actions CI (`workflows/ci.yml`) and PR template (`pull_request_template.md`).
- `docs/` — Repository audit (`AUDIT.md`) and project context (`PROJECT_CONTEXT.md`).
- `Innodata-Track1-Antigravity-Kit/` — Organizer Track 1 specifications, `Participant-Guide.pdf`, `BUILD-CHECKLIST.md`, `CODEX-REVIEW.md`.
- `step-03/`, `step-04/`, `STEP-02-*`, `STEP-03-*`, `STEP-04-*` — Step milestone briefs, templates, and drafts.
- `README.md`, `TECHNICAL-EXPLANATION.md`, `.env.example`, `.editorconfig`, `.gitignore`, `.gitattributes`, `pyproject.toml`.
- `audit-05/` — Local Step 5 Codex audit workspace (`~478.48 MB`), excluded from Git via `.gitignore`.
- `.venvs/` — Local Python virtual environments (`.venvs/click`, `.venvs/harbor`), excluded from Git via `.gitignore`.

## Environment variables
| Name | Purpose | Public or secret | Required |
|------|---------|------------------|----------|
| `GEMINI_API_KEY` | Optional Gemini REST review backend (`--provider auto` or `gemini`, sent via `x-goog-api-key` header) | Secret | No (N/A for `local-ast`) |
| `GOOGLE_API_KEY` | Fallback env var for Gemini REST review backend | Secret | No (N/A for `local-ast`) |
| `OPENAI_API_KEY` | Optional OpenAI Chat Completions review backend (`--provider auto` or `openai`) | Secret | No (N/A for `local-ast`) |
| `GITHUB_PERSONAL_ACCESS_TOKEN` / `GITHUB_TOKEN` | GitHub API / Git CLI authentication (`github-integration` skill) | Secret | Only if Credential Manager lacks push rights |

## Conventions
- Python 3.11+ with `from __future__ import annotations`, type hints (`mypy`), `ruff` lint & format, `LF` line endings enforced via `.gitattributes`, `.editorconfig`, and explicit `newline="\n"` in `factory/packager.py`.
- Git: branch `main`, Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`).
- Separate `.venvs/click` and `.venvs/harbor` environments; never mix target Click test packages with Harbor runtime.

## Decisions and known issues
- Hardened root `factory/` with `G1`–`G4`, `N1`, `F1`–`F2`, `H1`–`H2`, `D1` fixes plus `x-goog-api-key` header auth, `synthesizer` boundary validation, `ruff`/`mypy` enforcement, CI workflow, and expanded offline unit tests (`tests/test_verifier.py`, `tests/test_factory.py`).
- `audit-05/` (`~478 MB`) and `.venvs/` remain untouched locally and excluded via `.gitignore`; `runs/step02-pilot-20261205-2056`, `runs/step03-batch-20261205-2210`, and `runs/local-demo-20261205-2321` are tracked so published links work on GitHub.
- `coderabbit` CLI and `gh` CLI are not installed on the host, and `/boost` is not an installed skill/workflow.
