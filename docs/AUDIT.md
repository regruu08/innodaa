# December 15 follow-up

See the [audit, acceptance results and upgrade plan](UPGRADE.md) for the current revision. Earlier records below describe their respective snapshots.

# Security & Hardening Addendum

Core security, reproducibility, and grading findings (`H1`–`H3`, `G1`–`G4`, `N1`, `F1`–`F2`, `D1`) are verified in [VERIFICATION-REPORT.md](VERIFICATION-REPORT.md). This addendum records subsequent hardening applied on top of the audited verification baseline:

- **API credential & outbound transport safety (`factory/model_client.py`):** Moved optional Gemini authentication from `?key=` URL query strings to the `x-goog-api-key` request header and added an `https://` scheme check in `_post_json`. Unused in `--provider local` (`local-ast`) mode.
- **Generator backend & JUnit defensive guards (`factory/synthesizer.py`, `factory/scorer.py`):** Added explicit `backend.mode` validation (`local-ast`, `gemini`, `openai`) before synthesis and skipped malformed empty-name selectors in `parse_junit_outcomes`.
- **Expanded offline test coverage (`tests/test_factory.py`):** Added 6 unit tests covering backend auth/URL checks, static package layout requirements, raw XML + exception reconciliation, full upstream novelty grep filtering, CLI validation gates, and verifier template parity alongside existing `tests/test_scorer.py` and `tests/test_verifier.py` (`10` tests total).
- **CI, formatting, and repository hygiene (`.github/workflows/ci.yml`, `pyproject.toml`, `.gitignore`):** Added `ruff` / `mypy` enforcement, strict 5-package CI assertions over `runs/judge-final/packages/*`, relocated standalone verification scripts under `tools/`, organized reference docs under `docs/`, and tracked `runs/judge-final/` while excluding transient runs, `.venvs/`, and `.env*` secrets.
- **Immutable evidence logs note:** Raw execution logs and archived trial JSON files under `evidence/` are retained unmodified so their recorded SHA-256 hashes and timestamps remain verifiable; historical local Windows host paths appear only inside those archived raw logs.
- **Known non-blocking trade-off:** `factory/families.py` remains a single module containing all five Click feature-family generators (`local-ast` mode targets pinned `click` `8.5.1`).

---

## Full-Repository & Web Workbench Audit (2026-12-08)

Performed on `main` (`9b74b05`, post-merge of PR #2 FastAPI web workbench + Docker deployment and PR #3 zero-CDN UI redesign).

### Stack Summary
- **Core CLI & Task Factory (`factory/`):** Pure Python stdlib (`requires-python >= 3.11`, `[project].dependencies = []`), tested on Python `3.14.3` (Windows host) and `3.12-slim` (Linux containers). Targets pinned `pallets/click` `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and `harbor==0.25.0`.
- **Web Workbench (`app/`):** FastAPI (`>=0.115`) + Uvicorn (`>=0.32`) under `[project.optional-dependencies].web`, serving a self-contained zero-CDN single-page console (`app/static/index.html`) and 8 HTTP/SSE endpoints (`app/server.py`, `app/runner.py`).
- **CI/CD & Packaging:** GitHub Actions `.github/workflows/ci.yml` (`push` to `main` & `pull_request`), `.github/workflows/deploy-hf.yml` (`push` to `main` & `workflow_dispatch` for Hugging Face Spaces), `Dockerfile` (non-root UID `1000`, port `7860`, shallow dual-fetch of Click into `/opt/click`).
- **Verification Helpers & Test Suite (`tools/`, `tests/`):** 15 `pytest` tests (`test_factory.py`, `test_scorer.py`, `test_verifier.py`, `test_web.py`) plus `check_package.py` and `check_batch.py`.

### Quality-Gate Results (Observed on `2026-12-08`)
- `python -m ruff check factory app tests tools` → **PASS** (`All checks passed!`)
- `python -m ruff format --check factory app tests tools` → **PASS** (`22 files already formatted`)
- `python -m mypy factory app tests` → **PASS** (`Success: no issues found in 18 source files`)
- `python -m pytest tests -v` → **PASS** (`15 passed, 1 warning in 32.90s`; live Click integration tests passed against `../click`; 1 third-party `starlette.testclient` AnyIO deprecation warning)
- `.\.venvs\harbor\Scripts\python.exe tools/check_batch.py runs/judge-final/batch-index.json` → **PASS** (`5` packages, `10` trials reconciled; 1 third-party `harbor` `Task.checksum` deprecation warning)
- `python tools/check_package.py runs/judge-final/packages/*` → **PASS** (`5/5` static layout & SHA-256 digests verified)
- `python -m pip check` (host Python & `.venvs/harbor`) → **PASS** (`No broken requirements found.`)
- **Static Secret & Path Scan (`25` files across `app/`, `factory/`, `tests/`, `tools/`, `.github/`):** **PASS** (`0` leaked API keys/tokens, `0` TODO/FIXME comments, `0` `C:\Users\` path literals in source; `.env.example` holds empty keys only; no populated `.env` exists).

### Findings by Severity

#### P0 (Deployment Blockers)
- None in repository source, CI workflow, or Harbor packages. *(Operational note: `.github/workflows/deploy-hf.yml` intentionally skips Hugging Face Space sync cleanly (`exit 0`) until `secrets.HF_TOKEN` and `vars.HF_SPACE_ID` are configured in GitHub repository settings; Effort: `S`.)*

#### P1 (Correctness, Security & Documentation Alignment)
- **Unthrottled AST/git inspection endpoint & `X-Forwarded-For` trust (`app/server.py#L44-L63`, `app/server.py#L128-L138`):** `_enforce_rate_limit` guards `/api/generate`, `/api/generate/stream`, and `/api/mutation-demo`, leaving `POST /api/inspect-repo` (which runs synchronous Click AST parsing + multiple `git grep` subprocesses) without rate limiting. `_client_key()` also accepts raw `X-Forwarded-For` directly, which could be spoofed if deployed without a trusted reverse proxy normalizing the header. *(Effort: `S`)*
- **Token embedded in Git remote push URL (`.github/workflows/deploy-hf.yml#L64`):** While GitHub Actions masks `secrets.HF_TOKEN` in console logs, passing `${HF_TOKEN}` inside the `git push --force https://user:${HF_TOKEN}@huggingface.co/...` remote URL argument risks exposing credentials in process/subprocess diagnostic text if git fails outside masked channels; switching to `GIT_ASKPASS` or `http.extraHeader` hardens credential transport. *(Effort: `S`)*
- **README documentation drift (Resolved in this docs update — `README.md`):** Prior `README.md` documented only Track 1 CLI flows and omitted `app/`, `Dockerfile`, `deploy-hf.yml`, `tests/test_web.py`, and CI's expanded `mypy factory app tests` / `ruff check factory app tests tools` commands. *(Effort: `S`)*

#### P2 (Quality, Performance & Maintainability)
- **Monolithic feature-family module (`factory/families.py`):** Single `1,781`-line module bundles all 5 Click `8.5.1` family definitions, templates, and AST handlers; splitting into per-family submodules would ease maintenance when adding family #6 or new target repos. *(Effort: `M`)*
- **Global single-process worktree lock & SSE disconnect latency (`app/runner.py#L39`, `app/server.py#L170-L194`, `Dockerfile#L34`):** `_WORKTREE_LOCK` + `--workers 1` intentionally serializes live Click worktree operations and returns HTTP `409` on contention; if an SSE client disconnects mid-run, the worker thread holds the lock until `git worktree` / `pytest` finishes (~14–30s) before `finally` cleanup releases it. *(Effort: `M`)*
- **Default `GIT_SHA=dev` in HF Space pushes & skipped live web test in CI (`Dockerfile#L3-L4`, `.github/workflows/deploy-hf.yml#L59-L64`, `tests/test_web.py#L96-L100`):** HF Space Docker builds without `--build-arg GIT_SHA` display `live · dev · git-ready` in `/health`; CI runners without a sibling `../click` checkout skip `test_live_inspect_generate_download_and_mutation_with_local_click` (`pytest.skip`), relying on local/Docker runs for live Click integration coverage. *(Effort: `S`)*
- **Missing HTML `<meta name="description">` and inline favicon (`app/static/index.html`):** Standalone UI omits meta description and SVG data-URI favicon (causing standard browser `/favicon.ico` `404` probes in standalone runs). *(Effort: `S`)*
