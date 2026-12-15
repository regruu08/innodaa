# Technical Explanation · Click Coding Task Factory

## December 15 update

Read [the current design and evaluation](docs/TRACK1.md) and [per-test results](docs/track1-results.json) first. The original design record below describes the December 6 batch. The new generator adds rule composition, stricter local validation, scoped novelty checks and additional behavioral coverage. The [bundled index](runs/judge-final/batch-index.json) identifies the actual five packages and ten raw trials in this copy.

**Development tools.** OpenAI Codex (GPT-6) assisted implementation, testing and documentation. Three review agents evaluated regeneration, feature behavior and the judge workflow. Two additional agents independently attempted one task each. Their scores describe these two attempts only. The recorded factory runs used local Python AST generation without model inference or API credentials.

## Original design record

## 1. Objective, Repository Choice & Design Contract

The Click Coding Task Factory generates standalone Harbor `0.25.0` feature-development tasks from a pinned checkout of Pallets `click` (`8.5.1`, commit [`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`](https://github.com/pallets/click/tree/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1)). Among the three Track 1 starter repositories (`pallets/click`, `colinhacks/zod`, `open-source-parsers/jsoncpp`), `pallets/click` was chosen for its stable pure-Python CLI surface, `BSD-3-Clause` license, and native `pytest` runner without requiring a Node/pnpm build step or C++ compiler chain.

To satisfy Track 1 task-quality rules, every generated candidate must enforce these invariants:
- **Feature scope:** Proposes a realistic opt-in CLI/library behavior absent at both the pinned base commit (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and inspected upstream `origin/main` (`08b803cf32ceb2ae6a772c62d5da42757a897d44`) — no bug fixes, renamed equivalents, or upstream duplicates.
- **Public API testing & clean isolation:** Feature test suites assert observable CLI/library behavior without coupling to internal patch helper names, collect cleanly on the untouched base commit, fail on `nop` (`reward = 0.0`), and pass on `oracle` (`reward = 1.0`) while keeping existing Click regressions green.
- **Note on Click baseline test configuration:** Click's default `pyproject.toml` deselects stress tests (`31,000` parametrized stress cases); the initial baseline check recorded both the clean default suite (`2,356 passed, 102 skipped, 1 xfailed` in [`05-click-pytest-default.log`](evidence/step-01/20261205-114800/logs/05-click-pytest-default.log)) and an explicit stress pass (`30,000 passed, 1,000 skipped` in [`06-click-pytest-stress.log`](evidence/step-01/20261205-114800/logs/06-click-pytest-stress.log); independently re-verified across all `31,000` partitioned stress IDs in [`click-stress-partitioned.log`](evidence/step-05/click-stress-partitioned.log)).

---

## 2. Architecture & End-to-End Trace (`click-prompt-retry-limit`)

The factory entrypoint [`factory/cli.py`](factory/cli.py) (`_cmd_generate` and `_cmd_validate`) executes five modular stages outside the target Click checkout:

1. **Repository & Novelty Inspection ([`factory/repo_inspector.py`](factory/repo_inspector.py)):**
   - `inspect_repository()` verifies that the input checkout (`../click`) is clean (`git status --porcelain` empty), matches the exact 40-character `--base` SHA (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), resolves local `origin/main` (`08b803cf32ceb2ae6a772c62d5da42757a897d44`), and reads `pyproject.toml` (`name`, `version`, `license = "BSD-3-Clause"`, `requires-python`).
   - `_scan_python_symbols()` parses all modules in `src/click/*.py` via Python's `ast` module to record class and function spans (e.g., `src/click/termui.py:prompt`, `src/click/core.py:Command.parse_args`, `src/click/core.py:Option.__init__`).
   - `_collect_ast_test_nodes()` scans eight Click test modules (`test_options.py`, `test_commands.py`, `test_basic.py`, `test_formatting.py`, `test_shell_completion.py`, `test_termui.py`, `test_utils/test_prompt.py`, `test_types/test_Choice.py`) via `ast` to index valid, non-parametrized, non-skipped native test node IDs.
   - `check_keyword_novelty()` searches `src/click/*.py`, `CHANGES.md`, and upstream `origin/main` via full `git grep` (stripping the `<sha>:` prefix before target-file filtering so early unrelated hits cannot mask a target hit) to verify proposed API keywords do not exist at the pin or upstream.
2. **Portfolio Selection & Pairwise Deduplication ([`factory/synthesizer.py`](factory/synthesizer.py), [`factory/families.py`](factory/families.py)):**
   - `select_portfolio()` iterates `FAMILY_DEFINITIONS`, rejects duplicate `task_id` or `dimension` entries, and invokes `build_blueprint_for_family()` to verify required AST anchors, novelty in target files, and at least 3 resolved native regression selectors per task.
3. **Detached Worktree Synthesis ([`factory/synthesizer.py`](factory/synthesizer.py), [`factory/families.py`](factory/families.py)):**
   - `synthesize_task()` validates `backend.mode` (`local-ast`, `gemini`, `openai`) and checks out a fresh detached Git worktree (`git worktree add --detach`) at `base_commit` so candidates never stack patches and the base clone stays clean.
   - Tracing **`click-prompt-retry-limit`** end-to-end (final exported artifact links below):
     - `build_blueprint_for_family()` verifies `src/click/termui.py:prompt` in `symbol_locations`, confirms zero hits for `max_attempts`, `retry_budget`, and `max_retries` across `src/click/*.py`, `CHANGES.md`, and `08b803cf`, and resolves five native prompt tests (`test_prompt_cast_default`, `test_prompt_default_round_trips_through_type`, `test_prompt_default_validated_by_type`, `test_prompts_eof`, `test_choices_list_in_prompt`).
     - On the clean detached worktree, `synthesize_task()` writes [`test_prompt_retry_limit.py`](runs/judge-final/packages/click-prompt-retry-limit/tests/test_prompt_retry_limit.py) and confirms via `pytest --junitxml=...` that all 5 feature tests collect and fail on the clean base while all 5 selected regressions pass.
     - `_apply_prompt_retry_budget()` parses `src/click/termui.py` via `ast`, locates both `@t.overload` signatures and the implementation of `prompt` plus the `while True:` / `except UsageError as e:` / confirmation-mismatch anchors, inserts `max_attempts: int | None = None`, enforces eager validation (`max_attempts < 1` or `bool` -> `ValueError`), and increments `attempts` across both `UsageError` and mismatched confirmation inputs before raising `Abort() from None`.
     - `git diff --no-color` captures [`solution/feature.patch`](runs/judge-final/packages/click-prompt-retry-limit/solution/feature.patch), a post-patch worktree `pytest` pass verifies 10/10 passing tests, `ast.parse()` extracts the `fail_to_pass` node IDs, and `_instruction_prompt_retry()` renders [`instruction.md`](runs/judge-final/packages/click-prompt-retry-limit/instruction.md).
4. **Harbor Packaging ([`factory/packager.py`](factory/packager.py)):**
   - `export_harbor_package()` writes LF-only (`newline="\n"`) package files (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh` + `feature.patch`, `tests/test.sh`, `tests/score_results.py`, `tests/test_*.py`, `fail_to_pass.json`, `pass_to_pass.json`) and exports `score_results.py` directly from `factory/scorer.py` so host and container scoring never drift.
5. **Static & Harbor Verification ([`factory/harbor_runner.py`](factory/harbor_runner.py)):**
   - `check_static_package()` validates required files (including `solution/feature.patch` and `tests/score_results.py`), LF line endings, pinned `base_commit`, manifest uniqueness/disjointness, and computes the content SHA-256.
   - `run_harbor_trial()` runs `harbor run ... -a nop` and `harbor run ... -a oracle` inside Docker (`29.10.1`), and `trial_matches_manifest()` cross-checks exit codes, exception fields, official rewards, and re-parsed JUnit XML outcomes against manifests.

### Authored Logic vs. Repository-Derived Inputs

| Layer | Authored in Advance (`factory/`) | Derived from Target Repository & Runtime |
|---|---|---|
| Repo & Novelty | Target keyword lists per family (`FAMILY_DEFINITIONS`) | Git HEAD/upstream SHAs, `pyproject.toml` metadata, `ast` symbol line spans, `git grep` novelty hits, native `pytest` regression IDs |
| Synthesis & Patch | AST anchor traversal rules and behavioral logic per family (`families.py`), instruction/test templates | Live worktree file edits against pinned `base_commit`, `git diff` unified patch, worktree pre-check outcomes, `ast`-parsed `fail_to_pass` node IDs |
| Packaging & Grading | Shared `Dockerfile`, `solve.sh`, `test.sh`, and `score_results.py` (`packager.py`, `scorer.py`) | Content SHA-256, Harbor `Task.checksum`, per-trial JUnit XML, `reward.txt`, and `batch-index.json` |

In `local-ast` mode, generation is **deterministic** for a fixed input SHA and factory revision. Optional HTTP review hooks in [`factory/model_client.py`](factory/model_client.py) (`x-goog-api-key` header for Gemini / `Bearer` for OpenAI, HTTPS-checked in `_post_json`) remain inactive in `--provider local` mode (`model_id: none (local AST synthesizer)`).

---

## 3. Demonstrated Behavior, Novelty & Batch Evidence

### Final Verified Portfolio (`runs/judge-final`)

Verified against [runs/judge-final/batch-index.json](runs/judge-final/batch-index.json) via [`tools/check_batch.py`](tools/check_batch.py) and [`tools/render_results.py`](tools/render_results.py) (10 official final Docker trials `nop` and `oracle`, Click `8.5.1` at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, upstream `origin/main` inspected at `08b803cf32ceb2ae6a772c62d5da42757a897d44`; see [docs/VERIFICATION-REPORT.md](docs/VERIFICATION-REPORT.md)):

| Task | Nop features | Nop regressions | Oracle features | Oracle regressions | Nop reward | Oracle reward |
|---|---:|---:|---:|---:|---:|---:|
| [click-mutex-option-groups](runs/judge-final/packages/click-mutex-option-groups/instruction.md) | 0/9 | 5/5 | 9/9 | 5/5 | [0.0](runs/judge-final/harbor/click-mutex-option-groups/nop/2026-12-06__10-12-35/click-mutex-option-groups__qtUFxNZ/result.json) | [1.0](runs/judge-final/harbor/click-mutex-option-groups/oracle/2026-12-06__10-13-38/click-mutex-option-groups__gsqnGdn/result.json) |
| [click-prompt-retry-limit](runs/judge-final/packages/click-prompt-retry-limit/instruction.md) | 0/5 | 5/5 | 5/5 | 5/5 | [0.0](runs/judge-final/harbor/click-prompt-retry-limit/nop/2026-12-06__10-14-44/click-prompt-retry-limit__piZ9ZYH/result.json) | [1.0](runs/judge-final/harbor/click-prompt-retry-limit/oracle/2026-12-06__10-15-37/click-prompt-retry-limit__kZfRqnm/result.json) |
| [click-group-help-sections](runs/judge-final/packages/click-group-help-sections/instruction.md) | 0/4 | 5/5 | 4/4 | 5/5 | [0.0](runs/judge-final/harbor/click-group-help-sections/nop/2026-12-06__10-16-50/click-group-help-sections__CKpaJgX/result.json) | [1.0](runs/judge-final/harbor/click-group-help-sections/oracle/2026-12-06__10-17-49/click-group-help-sections__TcdASD6/result.json) |
| [click-completion-ranking](runs/judge-final/packages/click-completion-ranking/instruction.md) | 0/4 | 5/5 | 4/4 | 5/5 | [0.0](runs/judge-final/harbor/click-completion-ranking/nop/2026-12-06__10-18-55/click-completion-ranking__SGeB4CY/result.json) | [1.0](runs/judge-final/harbor/click-completion-ranking/oracle/2026-12-06__10-19-51/click-completion-ranking__C6Kjcan/result.json) |
| [click-choice-aliases](runs/judge-final/packages/click-choice-aliases/instruction.md) | 0/4 | 6/6 | 4/4 | 6/6 | [0.0](runs/judge-final/harbor/click-choice-aliases/nop/2026-12-06__10-21-19/click-choice-aliases__rsbbGd2/result.json) | [1.0](runs/judge-final/harbor/click-choice-aliases/oracle/2026-12-06__10-22-18/click-choice-aliases__MYvo5tP/result.json) |
| **Across five final packages** | **0/26** | **26/26** | **26/26** | **26/26** | **5 × 0.0** | **5 × 1.0** |

**Verified Raw Trial UUIDs (`runs/judge-final`):**
- `click-mutex-option-groups`: `nop` `ce46cdda-e0cd-4ef6-aea1-da7a1b986769`, `oracle` `566a56a8-66cd-44fd-91c0-8c3f2453ff7f`
- `click-prompt-retry-limit`: `nop` `5905c08d-276a-46e8-a294-fb63d2397ca7`, `oracle` `a20ee66a-71ce-4a88-bb28-6e5db8d6cdab`
- `click-group-help-sections`: `nop` `248a8a92-798c-4580-b6d4-10a62170b85d`, `oracle` `444c2603-89c1-4dfd-89ec-91772248d995`
- `click-completion-ranking`: `nop` `a397a5bc-4727-41de-b166-952c379332c4`, `oracle` `876a9bf1-2937-4d05-98e2-f4ed4e0c6a0b`
- `click-choice-aliases`: `nop` `5e81c536-6ee4-4004-8917-b56ac25262d1`, `oracle` `63f295b4-39e1-4a87-9503-778a4c4e86f2`

*(Note: `tests/test_options.py::test_missing_choice` is selected as a neighboring regression in both `click-mutex-option-groups` and `click-choice-aliases`, so the `26` regression column total sums per-package checks across all 5 packages.)*

### Historical Initial Baseline Archive (`runs/step03-batch-20261205-2210`)

The initial 5-task baseline batch is retained as **historical reference evidence** ([evidence/step-03/20261205-2210/batch-index.json](evidence/step-03/20261205-2210/batch-index.json)); it predates the verification `F1`, `F2`, and `G3` fixes included in `runs/judge-final`:

| Task (Initial Baseline) | Nop features | Nop regressions | Oracle features | Oracle regressions | Nop reward | Oracle reward |
|---|---:|---:|---:|---:|---:|---:|
| [click-mutex-option-groups](runs/step03-batch-20261205-2210/packages/click-mutex-option-groups/instruction.md) | 0/9 | 5/5 | 9/9 | 5/5 | [0.0](runs/step03-batch-20261205-2210/harbor/click-mutex-option-groups/nop/2026-12-05__22-10-08/click-mutex-option-groups__QHZvRPN/result.json) | [1.0](runs/step03-batch-20261205-2210/harbor/click-mutex-option-groups/oracle/2026-12-05__22-10-50/click-mutex-option-groups__Pbjee4E/result.json) |
| [click-prompt-retry-limit](runs/step03-batch-20261205-2210/packages/click-prompt-retry-limit/instruction.md) | 0/5 | 5/5 | 5/5 | 5/5 | [0.0](runs/step03-batch-20261205-2210/harbor/click-prompt-retry-limit/nop/2026-12-05__22-11-43/click-prompt-retry-limit__nbM6TvH/result.json) | [1.0](runs/step03-batch-20261205-2210/harbor/click-prompt-retry-limit/oracle/2026-12-05__22-12-23/click-prompt-retry-limit__ppMrA4M/result.json) |
| [click-group-help-sections](runs/step03-batch-20261205-2210/packages/click-group-help-sections/instruction.md) | 0/4 | 5/5 | 4/4 | 5/5 | [0.0](runs/step03-batch-20261205-2210/harbor/click-group-help-sections/nop/2026-12-05__22-13-16/click-group-help-sections__ru9zsNu/result.json) | [1.0](runs/step03-batch-20261205-2210/harbor/click-group-help-sections/oracle/2026-12-05__22-13-53/click-group-help-sections__rv2jUAT/result.json) |
| [click-completion-ranking](runs/step03-batch-20261205-2210/packages/click-completion-ranking/instruction.md) | 0/4 | 5/5 | 4/4 | 5/5 | [0.0](runs/step03-batch-20261205-2210/harbor/click-completion-ranking/nop/2026-12-05__22-14-41/click-completion-ranking__keMdkXu/result.json) | [1.0](runs/step03-batch-20261205-2210/harbor/click-completion-ranking/oracle/2026-12-05__22-15-19/click-completion-ranking__hyLZbNe/result.json) |
| [click-choice-aliases](runs/step03-batch-20261205-2210/packages/click-choice-aliases/instruction.md) | 0/4 | 6/6 | 4/4 | 6/6 | [0.0](runs/step03-batch-20261205-2210/harbor/click-choice-aliases/nop/2026-12-05__22-16-09/click-choice-aliases__YFiFTkW/result.json) | [1.0](runs/step03-batch-20261205-2210/harbor/click-choice-aliases/oracle/2026-12-05__22-16-50/click-choice-aliases__7bhU9t2/result.json) |
| **Across five historical packages** | **0/26** | **26/26** | **26/26** | **26/26** | **5 × 0.0** | **5 × 1.0** |

### Per-Task Differentiation & Novelty Summary

1. **`click-mutex-option-groups` (`src/click/core.py` — `Option.__init__`, `Option.consume_value`, `Command.parse_args`):** Rejects `>1` explicitly provided options in a shared `mutex_group` (`exit 2`, including shared-destination CLI + `envvar` switches tracked via `ctx._mutex_non_cli`), requires `>=1` when `mutex_required=True`, raises `TypeError` for `mutex_required=True` + `mutex_group=""`/`None`, ignores `DEFAULT`/`DEFAULT_MAP`, and allows repeated `multiple=True` options (`test_mutex_group_rejects_shared_dest_feature_switches`, `test_mutex_group_ignores_unset_defaults_and_preserves_help`). `0` hits at pin or upstream `08b803cf`.
2. **`click-prompt-retry-limit` (`src/click/termui.py` — `prompt`):** Opt-in `max_attempts: int | None = None` aborts via `click.Abort` (`exit 1`) on the Nth conversion or confirmation failure without consuming extra input lines (`test_prompt_max_attempts_aborts_without_reading_extra_attempt`). `0` hits at pin or upstream `08b803cf`.
3. **`click-group-help-sections` (`src/click/core.py` — `Command.__init__`, `Group.__init__`, `Group.format_commands`):** Groups visible subcommands under `Command(..., section=...)` headings ordered by `Group(..., section_order=...)` with shared column alignment across sections, omitting empty/all-hidden sections while falling back to `Commands:` (`test_group_help_renders_ordered_sections_and_unassigned`, `test_group_help_omits_empty_and_all_hidden_sections`). Unlike Task 1 (`core.py` parse-time validation, `exit 2`), Task 3 modifies `--help` layout formatting (`exit 0`). `0` hits for `section_order`/`help_section` at pin or `08b803cf`.
4. **`click-completion-ranking` (`src/click/shell_completion.py` — `CompletionItem`, `ShellComplete.get_completions`):** Adds `priority: int = 0` on `CompletionItem` and opt-in `rank_by_priority=True` stable descending sorting while keeping metadata intact and rejecting `bool`/non-`int` priorities (`test_completion_ranking_sorts_by_priority_with_stable_ties`). `0` hits for `rank_by_priority`/`completion_priority` at pin or `08b803cf`.
5. **`click-choice-aliases` (`src/click/types.py` — `Choice.__init__`, `Choice.convert`):** Resolves `aliases` to canonical choices via `normalize_choice` (supporting `case_sensitive=False` and `Enum`), rejects invalid targets/collisions/casefolded duplicates, and keeps standard invalid-choice errors (`test_choice_aliases_reject_invalid_or_colliding_configs`). `0` hits in `src/click/types.py` at pin or `08b803cf`.

---

## 4. Grading, Validation & Negative Control (Mutation Testing)

- **Scoring & Integrity ([`factory/scorer.py`](factory/scorer.py), `tests/score_results.py`, [`factory/harbor_runner.py`](factory/harbor_runner.py)):** `compute_reward()` and container-side `score_results.py` parse `step3-combined.xml`, match exact class/parametrized node IDs via `expected_ids`, reject suite errors, unexpected outcomes, skips, duplicates, or collection failures, assign `0.0` if any regression fails or the run is invalid, and otherwise return `feature_passed / feature_total`. On the host, `trial_matches_manifest()` cross-checks official `result.json`, subprocess exit code, exception fields, and raw XML outcomes.
- **Factory Unit & Verifier Tests ([`tests/`](tests/)):** [`tests/test_scorer.py`](tests/test_scorer.py), [`tests/test_verifier.py`](tests/test_verifier.py), and [`tests/test_factory.py`](tests/test_factory.py) cover the four synthetic outcome sets, missing/skipped/duplicate/unexpected/suite-error rejections, static package layout checks, raw XML vs manifest reconciliation, non-truncated upstream novelty filtering, CLI validation gates, HTTPS/header-only auth, and verifier template parity (`10` unit tests total).
- **Batch Cross-Checker ([`tools/check_batch.py`](tools/check_batch.py)):** Independently loads all 5 packages via Harbor's `Task` class, verifies distinct package paths/names/`Task.checksum` hashes, `base_commit`, 10 unique completed trial IDs without exceptions, and raw `step3-combined.xml` outcomes against manifests.
- **Negative Control — Prompt Retry Mutation ([`05-negative-control-prompt-retry.log`](evidence/step-03/20261205-2210/logs/05-negative-control-prompt-retry.log), Verification Retest [`mutation-retest.log`](evidence/step-05/mutation-retest.log)):**
  - Commenting out only the confirmation-mismatch `attempts += 1` increment in a disposable `click-prompt-retry-limit` worktree left invalid-type retry counting intact while letting mismatched confirmation prompts bypass `max_attempts=2` (`1 failed, 4 passed`, caught by `test_prompt_max_attempts_applies_to_confirmation_mismatch`, yielding partial credit `0.8` on the exported scorer).
  - Initial pilot complementary mutation on `click-mutex-option-groups` (removing `if is_required and not provided:`) failed `2 failed, 9 passed` ([`07-negative-control-mutation.log`](evidence/step-02/20261205-2056/logs/07-negative-control-mutation.log)).

---

## 5. Provenance, Limitations & Audit History

- **Fingerprints & Reconciled Revisions:**
  - Initial baseline source SHA-256 (`factory/*.py`, `pyproject.toml`, `tests/test_scorer.py`): `f37221f7db3640afcf3fbdfa358e86afcf59a8ae2f5b8da5ce610de1b994772d` ([`04-factory-fingerprint.log`](evidence/step-04/20261205-2314/logs/04-factory-fingerprint.log), produced historical `runs/step03-batch-20261205-2210`).
  - Audited candidate fingerprint (`factory/*.py`, `pyproject.toml`, `tests/test_scorer.py`, `tests/test_verifier.py`): `f1c5167652acaca7231dc6e41bf5331876f2eebb9cb39cb1cc0c3bdc19502500` ([`source-identity.json`](evidence/step-05/source-identity.json), produced canonical [`runs/judge-final`](runs/judge-final)).
  - Post-audit repository hardening (documented in [`docs/AUDIT.md`](docs/AUDIT.md)): header-only `x-goog-api-key` + HTTPS guard in `factory/model_client.py`, `backend.mode` guard in `factory/synthesizer.py`, empty-`names` guard in `factory/scorer.py`, `tests/test_factory.py`, relocated scripts under [`tools/`](tools/), and GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).
  - Historical archive accounting note: archived batch logs record `5` generation attempts (`2147`, `2150`, `2152`, `2201`, `2210`); historical `click-choice-aliases` oracle UUID in [`result.json`](runs/step03-batch-20261205-2210/harbor/click-choice-aliases/oracle/2026-12-05__22-16-50/click-choice-aliases__7bhU9t2/result.json) is **`7ed0cc60-5e92-455c-bef7-2ad7e2d312e6`**, while the final verified `click-choice-aliases` oracle UUID in `runs/judge-final` is **`63f295b4-39e1-4a87-9503-778a4c4e86f2`**.
- **Early Synthesis Failure Progression (Historical Logs):**
  1. `2147`: Unescaped `\n` inside triple-quoted test template caused collection `SyntaxError`; fixed via raw string literals ([`02-factory-generate-count5.log`](evidence/step-03/20261205-2147/logs/02-factory-generate-count5.log)).
  2. `2150`: `CliRunner.invoke()` monkeypatch on `visible_prompt_func` hit empty input stream; replaced with `CliRunner.invoke(..., input="bad1\nbad2\n999\n")` + `sys.stdin` assertion ([`01-factory-generate-count5.log`](evidence/step-03/20261205-2150/logs/01-factory-generate-count5.log)).
  3. `2152`: Accepted `3/5` (`help-sections` & `completion-ranking` got `nop=0.25` from passing opt-out defaults); tightened opt-out assertions and JUnit XML clean-base prechecks ([`01-factory-generate-count5.log`](evidence/step-03/20261205-2152/logs/01-factory-generate-count5.log)).
  4. `2201` -> `2210`: Mutation testing showed 4-line confirmation input aborted via EOF instead of attempt budget; replaced with `"a\nb\nc\nd\nok\nok\n"` before regenerating `2210` (`456.17s`), later audited and updated with security/grading/behavior fixes (`H1`–`H3`, `G1`–`G4`, `N1`, `F1`–`F2`, `D1`) to produce `runs/judge-final`.
- **Limitations & Network Behavior:**
  - *Pinned scope:* `_apply_*` AST handlers in `factory/families.py` target Click `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`); adding a 6th family requires one new `FamilyDefinition` + handler, and targeting another repo (`zod`/`jsoncpp`) requires updating AST/Docker/test adapters.
  - *Regression subset & network:* Each task evaluates `5–6` targeted neighboring Click regressions (`26` total checks per batch) after establishing the full Click baseline suite. Docker image builds (`environment/Dockerfile`) pull `python:3.12-slim`, clone Click `cf19179e`, and install `pytest==9.2.0`; once built, container grading reads only local manifests and scripts (note Harbor's default `NetworkPolicy` permits network access unless explicitly restricted).

---

## 6. Tools, Models, Reused Components & Current Status

- **AI Development Tooling Used:** IDE-integrated LLM coding assistant running **Gemini 4 Hydrogen** (pipeline implementation, hardening, and repository polish) alongside an independent **OpenAI CLI coding agent** (clean-room reproduction, security/integrity verification, and behavioral fixes recorded in [`docs/VERIFICATION-REPORT.md`](docs/VERIFICATION-REPORT.md)).
- **Factory Runtime Generation Mode:** Deterministic `local-ast` (`model_id: none (local AST synthesizer)`). External runtime API credentials were **N/A** for the delivered batch; optional `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `OPENAI_API_KEY` hooks in `factory/model_client.py` were not used during batch generation.
- **Reused Components:** `pallets/click` `8.5.1` (`BSD-3-Clause`), `pytest` (`9.2.0` / `9.1.1`, `MIT`), `harbor` `0.25.0` (`Apache-2.0`) & Docker `29.10.1`, plus Track 1 static/batch helpers under [`tools/`](tools/) (`check_package.py`, `check_batch.py`, `render_results.py`, `build_delivery.py`).
- **Audit & Delivery Status:** Clean-room verification is **complete** ([`docs/VERIFICATION-REPORT.md`](docs/VERIFICATION-REPORT.md), [`runs/judge-final/batch-index.json`](runs/judge-final/batch-index.json), [`docs/Participant-Guide.pdf`](docs/Participant-Guide.pdf)). The [walkthrough](docs/walkthrough.mp4) shows the workbench and the [fresh results](docs/validation.json) cover all ten Docker trials. Portal submission remains with the participant.

The December 15 revision used OpenAI Codex (GPT-6) for code review, implementation and test automation. Playwright and Chromium exercised the interface. FFmpeg trimmed idle time and added captions to the screen recording. Ruff, mypy, pip-audit, Prettier and the Python test suite supported verification. The five new tasks used the local AST pipeline. External model review is opt-in.
