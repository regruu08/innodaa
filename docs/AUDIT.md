# Repository Audit (`innodaa`)

**Date:** 2026-12-06  
**Scope:** Full repository audit, quality-gate verification, remediation (`G1`–`G4`, `N1`, `F1`–`F2`, `H1`–`H2`, `D1`, lint/format/security/tests/CI), and GitHub push readiness for `https://github.com/regruu08/innodaa.git`.

---

## 1. Stack & Repository Summary

- **Project:** `innodata-track1-factory` `0.1.0` (`pyproject.toml`, `setuptools>=68`, `requires-python = ">=3.11"`, zero runtime dependencies; `dev` group `pytest>=8.0`, `ruff>=0.8`, `mypy>=1.11`).
- **Entry Points:** `python -m factory {generate,validate}` (`factory/__main__.py`, `factory/cli.py`).
- **Host Environment Observed:** Windows 11 (`10.0.26300`), Python `3.14.3`, Git `2.49.0.windows.1`, Docker `29.10.1`, Harbor `0.25.0` (`.venvs/harbor/Scripts/harbor.exe`), Click `8.5.1` baseline checkout at `..\click` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, clean).
- **Local Preserved Audit:** `audit-05/` (`478.48 MB`, contains independent Step 5 audit workspace) is retained intact on disk and ignored via `.gitignore`.

---

## 2. Initial Findings & Remediations Applied

| ID / Priority | Original Issue | Resolution |
|---|---|---|
| P0 · `.gitignore` (`audit-05/` & `runs/`) | `audit-05/` (`478.48 MB`) was unignored while `runs/` ignored linked documentation batches (`step03-batch-20261205-2210`, `local-demo-20261205-2321`). | **Fixed** in `.gitignore`: ignores `audit-05/`, `.env*` (except `.env.example`), and `runs/*`, while explicitly tracking `runs/step02-pilot-20261205-2056/`, `runs/step03-batch-20261205-2210/`, and `runs/local-demo-20261205-2321/`. |
| P0 · `.venvs/harbor` install (`H1`) | `.venvs/harbor` lacked editable `innodata-track1-factory` and `pytest`, failing outside-root `-m factory` and `-m pytest`. | **Fixed**: added `ruff>=0.8` and `mypy>=1.11` alongside `pytest>=8.0` in `[dependency-groups] dev`, installed `-e "." --group dev` into `.venvs/harbor`, and updated `README.md` (`H1` + `H2` POSIX + `--provider local`). |
| P0 · External CLIs (`/code-review`, `/autofix`, `/boost`) | `coderabbit` CLI and `gh` CLI are not installed on the host, and `/boost` does not exist in `~/.gemini` or `.agents`. | **Blocked / Documented**: Cannot run `coderabbit` or `gh` PR `/autofix` locally without installing those CLIs / opening a PR; local quality gates (`ruff`, `mypy`, `pytest`, `check_batch.py`, secret scan) run instead. |
| P1 · Validation & Scorer integrity (`G1`–`G4`) | `_cmd_validate` allowed populated `--out` and checked rewards only; `--no-run-harbor` reported `accepted_count: 1`; `packager.py` duplicated drifted scorer logic and lacked `set -euo pipefail` / `PYTEST_RC <= 1`; `scorer.py` ignored `<testsuite errors>`, unexpected tests, and nested/parametrized IDs; `check_static_package` skipped `feature.patch`/`score_results.py`. | **Fixed** in `factory/cli.py`, `factory/harbor_runner.py`, `factory/packager.py`, `factory/scorer.py`, and tested in `tests/test_verifier.py` + `tests/test_factory.py`. |
| P1 · Upstream novelty false-negative (`N1`) | `check_keyword_novelty` kept `sha:` prefix and truncated `[:10]` before target filtering. | **Fixed** in `factory/repo_inspector.py` and verified by regression test in `tests/test_factory.py`. |
| P1 · Click AST family edge cases (`F1`, `F2`) | Shared-destination envvar/CLI mutex collisions and `mutex_group=""` + `mutex_required=True` error type (`F1`); cross-section help description alignment (`F2`). | **Fixed** in `factory/families.py` and verified against `..\click` in `.venvs/click`. |
| P1 · Gemini key in URL query string | `model_client.py` passed `api_key` via `?key=` URL query parameter. | **Fixed** in `factory/model_client.py` using `x-goog-api-key` header and HTTPS scheme validation; verified via `tests/test_factory.py`. |
| P1 · Low factory unit test coverage | Root `tests/` only covered `scorer.py` (2 tests). | **Fixed**: added `tests/test_verifier.py` and `tests/test_factory.py`. |
| P2 · Lint, formatting, `ARG001`, CI/config hygiene | `ruff check` (`I001`), `ruff format --check` (11 files), `ARG001` (`synthesizer.py`), and missing `.editorconfig`/`.env.example`/`.github/workflows/ci.yml`. | **Fixed**: validated `backend.mode` in `synthesizer.py`, added `[tool.ruff]` & `[tool.mypy]` in `pyproject.toml`, formatted codebase, and added `.editorconfig`, `.env.example`, `.github/workflows/ci.yml`, `.github/pull_request_template.md`. |
| P2 · Remaining low risks | `factory/families.py` remains a 1,769-line single module; 234 historical `evidence/`/`runs/` logs preserve `C:\Users\anujs\...` paths for checksum provenance; system global Python has 51 `pip-audit` CVEs (`.venvs/harbor` uses patched deps and `factory` has `dependencies = []`). | **Documented** (deferred structural split to avoid unnecessary churn). |
