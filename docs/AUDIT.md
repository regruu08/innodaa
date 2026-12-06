# Hardening Addendum Beyond Step 5

All core Track 1 findings (`H1`–`H3`, `G1`–`G4`, `N1`, `F1`–`F2`, `D1`) are verified in [STEP-05-AUDIT-REPORT.md](../STEP-05-AUDIT-REPORT.md). This addendum records subsequent hardening added on top of the Step 5 codebase:

- **API credential & outbound transport safety (`factory/model_client.py`):** Moved optional Gemini authentication from `?key=` URL query strings to the `x-goog-api-key` request header and added an `https://` scheme check in `_post_json`. Unused in `--provider local` (`local-ast`) mode.
- **Generator backend & JUnit defensive guards (`factory/synthesizer.py`, `factory/scorer.py`):** Added explicit `backend.mode` validation (`local-ast`, `gemini`, `openai`) before synthesis and skipped malformed empty-name selectors in `parse_junit_outcomes`.
- **Expanded offline test coverage (`tests/test_factory.py`):** Added 6 unit tests covering backend auth/URL checks, static package layout requirements, raw XML + exception reconciliation, full upstream novelty grep filtering, CLI validation gates, and verifier template parity alongside existing `tests/test_scorer.py` and `tests/test_verifier.py` (`10` tests total).
- **CI, formatting, and repository hygiene (`.github/workflows/ci.yml`, `pyproject.toml`, `.gitignore`):** Added `ruff` / `mypy` enforcement, strict 5-package CI assertions over `runs/judge-final/packages/*`, relocated standalone verification scripts under `tools/`, and tracked `runs/judge-final/` while excluding transient runs, `.venvs/`, and `.env*` secrets.
- **Known non-blocking trade-off:** `factory/families.py` remains a single module containing all five Click feature-family generators (`local-ast` mode targets pinned `click` `8.5.1`).
