# Project Context

Filled in during repository audit and kept current. Read before every task.

## Overview
- **Purpose:** Automated benchmark-task factory (`factory/`) that inspects Pallets `click` `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) via AST and synthesizes standalone Harbor `0.25.0` feature-development packages in detached Git worktrees, paired with a FastAPI + vanilla HTML/CSS/JS evaluator web workbench (`app/`) and container deployment setup.
- **Audience / users:** Hackathon judges, benchmark evaluators, and developers inspecting the pre-verified `runs/judge-final/` portfolio or running live AST inspection, synthesis, grading, mutation control, and Harbor `.zip` export.
- **Deployment target and URL:** GitHub repository [`regruu08/innodaa`](https://github.com/regruu08/innodaa) (`main`); Docker image (`Dockerfile`, port `7860`, Uvicorn single-worker) with optional automated Hugging Face Spaces sync via `.github/workflows/deploy-hf.yml` (`secrets.HF_TOKEN` + `vars.HF_SPACE_ID`). Local web server runs at `http://127.0.0.1:7860`.

## Stack
- **Language / framework / versions:**
  - Core factory (`factory/`): Pure stdlib Python (`requires-python >= 3.11`, `dependencies = []`, tested on Python `3.14.3` host & `3.12-slim` Docker).
  - Web layer (`app/`): Optional extra `[web]` (`fastapi>=0.115`, `uvicorn[standard]>=0.32`), plus `harbor==0.25.0` in isolated `.venvs/harbor`.
- **Styling / UI:** Zero-CDN self-contained vanilla HTML/CSS/JS in `app/static/index.html` (system sans/monospace typography, light engineering theme, native `<dialog closedby="any">`, ARIA `tablist` / `radiogroup`, SSE streaming).
- **Data / backend / auth:** File-based artifacts (`runs/judge-final/batch-index.json`, JUnit XML, Git worktrees of `../click` or `/opt/click`); no database or user auth. Optional external LLM review hooks (`GEMINI_API_KEY` / `GOOGLE_API_KEY` via `x-goog-api-key` header, `OPENAI_API_KEY` via `Bearer`) are unused in default deterministic `local-ast` mode.
- **Package manager and Python version:** `pip` + `pyproject.toml` (`setuptools>=68`), Python `3.11+` (`3.14.3` host / `3.12-slim` container / `pytest==9.2.0` inside Click/Harbor containers).

## Commands
| Task | Command |
|---|---|
| Install core + dev tools | `python -m pip install -e "." --group dev` |
| Install core + web runtime | `python -m pip install -e ".[web]"` |
| Run web dev server (local) | `python -m uvicorn app.server:app --host 127.0.0.1 --port 7860 --workers 1` |
| Lint | `python -m ruff check factory app tests tools` |
| Format check | `python -m ruff format --check factory app tests tools` |
| Typecheck | `python -m mypy factory app tests` |
| Tests | `python -m pytest tests -v` |
| Batch integrity check | `.\.venvs\harbor\Scripts\python.exe tools/check_batch.py runs/judge-final/batch-index.json` |
| Static package check | `python tools/check_package.py runs/judge-final/packages/<task_id>` |
| Docker build & run | `docker build --build-arg GIT_SHA=$(git rev-parse --short HEAD) -t innodaa-web-check .` then `docker run --rm -d -p 7860:7860 --name innodaa-web innodaa-web-check` |
| Verify all CI gates | Run lint + format check + typecheck + pytest + `check_package.py` across all 5 packages |

## Structure
```text
innodaa/
├── factory/                # Zero-dependency CLI & Harbor package factory
│   ├── __main__.py         # `python -m factory` entrypoint
│   ├── cli.py              # `generate` and `validate` commands
│   ├── specs.py            # Frozen dataclasses (SymbolLocation, NoveltyCheck, RepoContext, FeatureBlueprint, SynthesizedTask, AttemptRecord)
│   ├── repo_inspector.py   # Clean-checkout validation, AST span & test indexing, git grep novelty check
│   ├── families.py         # 5 Click 8.5.1 feature family specs, templates, and AST handlers
│   ├── synthesizer.py      # Portfolio selection + detached Git worktree synthesis & nop/oracle pytest prechecks
│   ├── packager.py         # LF-only Harbor 0.25.0 package writer (exports factory/scorer.py)
│   ├── harbor_runner.py    # Static integrity/digest validation + Harbor Docker trial execution & reconciliation
│   ├── scorer.py           # Shared host/container JUnit XML scorer (validates 0.0 / partial / 1.0 rewards)
│   └── model_client.py     # Local/Gemini/OpenAI backend resolver & HTTPS header-only helper
├── app/                    # FastAPI web workbench & evaluator UI
│   ├── server.py           # FastAPI routes, lifespan cache, rate limiting, SSE stream, safe ZIP downloads
│   ├── runner.py           # Worktree lock wrapper over factory/, negative-control mutations, offline batch verifier
│   └── static/index.html   # Zero-CDN accessible SPA evaluator console
├── tools/                  # Standalone verification & delivery helpers
├── tests/                  # Unit & integration tests (test_factory.py, test_scorer.py, test_verifier.py, test_web.py)
├── runs/                   # Delivered canonical `judge-final/` batch (5 packages, 10 trials) & historical `step03-batch-20261205-2210/`
├── evidence/               # Immutable step-01..step-05 audit logs and artifacts
├── docs/                   # VERIFICATION-REPORT.md, AUDIT.md, PROJECT_CONTEXT.md, Participant-Guide.pdf
├── .github/workflows/      # ci.yml (lint/type/test/packages) & deploy-hf.yml (HF Spaces sync on main)
├── Dockerfile              # python:3.12-slim non-root container with /opt/click shallow dual-fetch
├── .dockerignore           # Excludes caches, .git, .venvs, evidence, .env*
└── pyproject.toml          # Build metadata, optional [web], dev group, ruff & mypy config
```

## Environment variables
| Name | Purpose | Public or secret | Required |
|---|---|---|---|
| `INNO_CLICK_REPO` | Override local `pallets/click` checkout path (defaults to `/opt/click` then `../click`) | Config | No |
| `INNO_CLICK_PYTHON` | Override Python binary with Click pytest environment (defaults to `.venvs/click` then `sys.executable`) | Config | No |
| `INNO_GIT_SHA` | Build SHA displayed in UI header and `/health` (`dev` by default) | Public | No |
| `PORT` | Uvicorn listening port inside Docker (`7860` default) | Config | No |
| `GEMINI_API_KEY` | Optional Gemini API key (`--provider gemini\|auto`, sent via `x-goog-api-key`) | Secret | No (`local-ast` default) |
| `GOOGLE_API_KEY` | Fallback env var for Gemini API key | Secret | No |
| `OPENAI_API_KEY` | Optional OpenAI API key (`--provider openai\|auto`, sent via `Authorization: Bearer`) | Secret | No |
| `HF_TOKEN` | GitHub Actions secret for pushing staged Space bundle to Hugging Face | Secret | Only for HF deploy |
| `HF_SPACE_ID` | GitHub Actions variable (`owner/space`) for HF Space sync | Public/Config | Only for HF deploy |

## Conventions
- **Zero-dependency core:** Never add third-party packages to `[project].dependencies` in `pyproject.toml`; keep web extras under `[project.optional-dependencies].web` and test/lint tools under `[dependency-groups].dev`.
- **Line endings & encoding:** `.gitattributes` and `.editorconfig` enforce UTF-8 and Unix LF endings across `.py`, `.sh`, `.patch`, `.toml`, `.json`, `.md`. Container scripts under `runs/judge-final/` fail validation if CRLF appears.
- **Formatting & strict typing:** Ruff (`line-length = 100`, `select = ["E", "F", "W", "I", "B", "UP", "S", "SIM", "ARG"]`) and `mypy` (`disallow_untyped_defs = true`) must pass across `factory app tests` (`ruff` also checks `tools`).
- **Protected artifacts:** Never mutate `runs/judge-final/` or `evidence/` logs, and never leak host paths (`C:\Users\...`) in `app/runner.py` responses.
- **Commit style & branching:** Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`). Tag `v1.0-track1-submission` locks the CLI snapshot on `253d270`.

## Decisions and known issues
- `factory/families.py` (`1,781` lines) bundles all 5 Click `8.5.1` feature handlers in one file by design; targeting a different repository or adding new families requires new AST/patch adapters.
- `app/runner.py` uses a non-blocking single-process `_WORKTREE_LOCK` paired with `--workers 1` in `Dockerfile`, returning HTTP `409` if two live synthesis/mutation runs overlap.
- `POST /api/inspect-repo` is not rate-limited via `_enforce_rate_limit` (unlike `/api/generate*` and `/api/mutation-demo`), and `_client_key()` reads unvalidated `X-Forwarded-For` headers when directly exposed (documented in `docs/AUDIT.md`).
