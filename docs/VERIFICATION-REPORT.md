# Independent Security & Integrity Verification Report

## Verdict and provenance

**Initial baseline handoff — FAIL (repackaging/validator gaps). Final Verified Portfolio (`runs/judge-final`) — PASS on the tested Windows host with Linux containers.** The initial five baseline tasks reproduced byte for byte and earned their historical rewards in ten replay trials. Verification nevertheless uncovered ways a flawed run could falsely pass and two reference implementations that missed stated edge-case behavior. The final five packages include those fixes and passed ten fresh Docker trials. Evaluate [the canonical final batch](../runs/judge-final/batch-index.json) alongside [the Hardening Addendum](AUDIT.md).

| Artifact | Located and verified |
|---|---|
| Original baseline workspace | `<repo-root>` (initial `factory/`, judge docs at root, `.gitignore` excluding `runs/`). Historical file listing: [original-status.txt](../evidence/step-05/original-status.txt) |
| Initial baseline fingerprint | `f37221f7db3640afcf3fbdfa358e86afcf59a8ae2f5b8da5ce610de1b994772d`. Independently matched [04-factory-fingerprint.log](../evidence/step-04/20261205-2314/logs/04-factory-fingerprint.log). |
| Audited source fingerprint | Isolated verification copy (`factory/`, unit tests, `pyproject.toml`) SHA-256 `f1c5167652acaca7231dc6e41bf5331876f2eebb9cb39cb1cc0c3bdc19502500`. Sorted UTF-8 relative names with 8-byte big-endian lengths and per-file digests: [source-identity.json](../evidence/step-05/source-identity.json) |
| Initial baseline records | All ten raw baseline trial records archived in [resolved baseline index](../evidence/step-03/20261205-2210/batch-index.json), [packages](../runs/step03-batch-20261205-2210/packages), and [raw Harbor trials](../runs/step03-batch-20261205-2210/harbor) (`2201` index superseded). |
| Official specification | [Participant-Guide.pdf](Participant-Guide.pdf) |
| Final verified batch | [runs/judge-final/batch-index.json](../runs/judge-final/batch-index.json) (10 distinct final trial UUIDs; pre-fix replay per-test outcomes archived in [original-per-test.json](../evidence/step-05/original-per-test.json) and [replay-per-test.json](../evidence/step-05/replay-per-test.json)). |
| Delivery packaging | Reproducible ZIP bundler in [tools/build_delivery.py](../tools/build_delivery.py) (verified end-to-end from extracted archive). |

**Environment.** December 5–6, 2026, Asia/Kolkata. Windows 11 build 26300, PowerShell 7.6.9, Git 2.49.0.windows.1, Python 3.14.3, pytest 9.2.0, Harbor 0.25.0, Docker Desktop Linux engine 29.10.1. Click 8.5.1 release tag and clean detached HEAD both resolved to `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. Inspected upstream `08b803cf32ceb2ae6a772c62d5da42757a897d44`. Separate new venvs installed Click's test group and Harbor. Pip and Docker build caches were available. A cold download on another network and a native POSIX host installation remain unverified. Linux containers ran cleanly.

**Attribution.** Primary synthesis, packaging, and hardening were authored using IDE LLM tooling (Gemini 4 Hydrogen); an independent clean-room verification pass using an OpenAI CLI coding agent installed, reviewed, reproduced, and corrected the `local-ast` route without model API credentials in subprocesses. Optional HTTP model hooks were inspected statically without execution.

## Coverage ledger

18 implementation, test, tool and build files, root documents/configs and ten files per generated package. [coverage.csv](../evidence/step-05/coverage.csv) lists the path, number of lines, review method and byte digest for each reviewed version. The reviewed materials include all 50 baseline-replay and 50 final package files. Identical shared files were compared by bytes and reviewed once per version. This inventory separates authored code from upstream Click, venv dependencies, caches, briefs and raw machine data. Git identity, native pytest, checksums and raw JUnit validate those external inputs and outputs.

| Path and scope | Review or test |
|---|---|
| [`tools/check_batch.py`](../tools/check_batch.py) (relocated verifier helper) | Index path, identity, role, exception, duplicate and JUnit checks. Executed across batches. |
| [`tools/check_package.py`](../tools/check_package.py) (relocated static helper) | Portable static checker, pin and framed file digest. |
| [`tools/render_results.py`](../tools/render_results.py) (relocated doc helper) | Generates documentation tables from audited evidence and project-relative links. |
| `factory/__init__.py` (1–4) | Factory package and version; public import exercised. |
| `factory/__main__.py` (1–8) | Module dispatch to `cli.main`; judge CLI exercised. |
| `factory/cli.py` (1–314) | `generate`, `validate`, parser, provider/path discovery, fresh output and recorded counts. Findings G1/G2. |
| `factory/families.py` (1–1759) | All five family registrations, public prompts/tests, AST edit handlers, backends and dispatch. Findings N1, F1 and F2. |
| `factory/harbor_runner.py` (1–247) | Package bytes, roles, subprocess exit, result lookup, XML and official reward. Finding G1. |
| `factory/model_client.py` (1–123) | Local and automatic backend resolution; optional authenticated HTTP branches hardened in [AUDIT.md](AUDIT.md). |
| `factory/packager.py` (1–158) | Task TOML, Docker build pin, independent solution, verifier, standalone scoring and export. Finding G3. |
| `factory/repo_inspector.py` (1–216) | Git state, metadata, source/test AST inventory, upstream search. Finding N1. |
| `factory/scorer.py` (1–243) | Manifest validation, JUnit parsing and exact role-specific outcome maps, invalid and fractional credit. Finding G3. |
| `factory/specs.py` (1–102) | Field types and serialization for repository context, blueprints, attempts, synthesis and provenance. |
| `factory/synthesizer.py` (1–211) | Portfolio, fresh detached worktree, native base/patched pytest prechecks, diff and cleanup on exit. |
| `pyproject.toml` | Build metadata, Python requirement, dev dependency group, `ruff` & `mypy` config. H1. |
| `tests/test_scorer.py` (1–111) | Scoring fixtures, including regressions, duplicates, missing and skipped results. |
| `tests/test_verifier.py` (1–28) | Added regression for standalone scoring, class/parameter IDs, missing XML and extra errors. |
| `tools/build_delivery.py` | Enumerates versioned deliverables and tracked runs; preserves script mode and LF. |
| `README.md` | Judge quickstart, setup commands, provenance, packaging and line endings. See H1–H3. |
| `TECHNICAL-EXPLANATION.md` | Architecture, novelty, verification trace and tool disclosure. See H1–H3, D1. |
| `.gitignore`, `.gitattributes` | Tracked `runs/judge-final/` & baseline comparison run; LF normalization. See H3. |

For each package, the review covered `instruction.md`, `task.toml`, Dockerfile, solve script, unified patch, feature test file, two disjoint selector manifests, verifier shell and Python scorer. The Docker build clones the specified base. Reference and verifier mounts enter at their respective Harbor stages. Actual verifier stdout showed `/app/src/click/__init__.py`. [Package comparison](../runs/judge-final/packages) · [identity-comparison.json](../evidence/step-05/identity-comparison.json)

## Requirements and review findings

| Finding | Original symptom and impact | Correction and evidence |
|---|---|---|
| H1 · High · README setup | Documented Harbor-only installation left `pytest` missing. Both delivered and fresh Harbor interpreters returned exit 1. | Install `--group dev` in `.venvs/harbor`. Original and corrected command outputs: [original-scorer.log](../evidence/step-05/original-scorer.log), [install-judge.log](../evidence/step-05/install-judge.log), [final-factory-tests.log](../evidence/step-05/final-factory-tests.log). |
| H2 · Medium · README commands | Primary commands used Windows paths only, and `--provider auto` could call an external backend. | Document both shells and select `--provider local`. Windows executed; native POSIX host recipe is marked untested. |
| H3 · High · Git delivery | Initial workspace had zero tracked files and ignored `runs/`. A Git-only checkout missed exported packages and checkers. | Tracked `factory/`, `tests/`, `tools/`, docs, and `runs/judge-final/` via narrow `.gitignore` exceptions plus portable [build_delivery.py](../tools/build_delivery.py). [handoff.md](../evidence/step-05/handoff.md) |
| G1 · High · `cli._cmd_validate` / `harbor_runner` | A copied historical output tree plus a simulated failed launch returned success. The validator checked rewards alone. | Reject populated output, allocate fresh role directories, compare subprocess status, official result, exceptions, role, actual manifest IDs, raw XML, summary and reward. Fresh positive validate and negative replay: [validate-final-mutex.log](../evidence/step-05/validate-final-mutex.log), [source-after.log](../evidence/step-05/source-after.log). |
| G2 · Medium · `cli._cmd_generate` | Ungraded single-task manifest claimed one acceptance although the CLI labelled the task `GENERATED_UNVERIFIED`. | Both representations now report `null` accepted count when grading is skipped. [source-after.log](../evidence/step-05/source-after.log) |
| G3 · High · packager verifier / `scorer` | Wrong import or pytest internal exit still called the scorer. A JUnit fixture with an extra collection error and all selected IDs green returned 1.0. | Stop on setup/manifest failures and pytest exits above 1. Export the same stand-alone scorer used on the host. Suite errors, missing/skipped/duplicate or unexpected records invalidate positive credit. [source-after.log](../evidence/step-05/source-after.log), [final-score-cases.log](../evidence/step-05/final-score-cases.log) |
| G4 · Medium · `harbor_runner.check_static_package` | In two disposable copies the initial static check accepted a missing reference patch or a missing standalone scorer. | Both incomplete layouts now fail with the missing filename. [package-layout-before.log](../evidence/step-05/package-layout-before.log), [package-layout-after.log](../evidence/step-05/package-layout-after.log) |
| N1 · High · `repo_inspector.check_keyword_novelty` / `families.build_blueprint_for_family` | A concrete upstream-only target hit after twelve unrelated hits was accepted. The gate compared SHA-prefixed `git grep` output to a bare file path and truncated it before filtering. | Inspect the full git result, strip the known SHA prefix and surface git errors. All 26 public feature tests also fail as expected on the recorded upstream HEAD. [upstream-behavior.log](../evidence/step-05/upstream-behavior.log) |
| F1 · High · `families._apply_mutex_groups` | A single environment flag using a shared destination incorrectly conflicted; one CLI flag plus its sibling's environment value incorrectly succeeded. Empty required-group exception mismatched prompt text. | Track contributing option; retain environment evidence when CLI masks a sibling. Define validation precedence explicitly. Extended assertions cover single, mixed and dual-env cases. [family-before.txt](../evidence/step-05/family-before.txt), [final-family-probes.log](../evidence/step-05/final-family-probes.log) |
| F2 · Medium · `families._apply_group_help_sections` | Cross-section help descriptions began at columns 20 and 5 although the prompt specified aligned descriptions. | Share visible command width across sections. Added public help-output assertion across all four example descriptions. [final-family-probes.log](../evidence/step-05/final-family-probes.log) |
| D1 · Low · historical baseline records & docs | Initial baseline notes stated four runs while listing five directories, miscopied choice oracle UUID, and overstated network isolation. | Preserved raw logs untouched. Updated [TECHNICAL-EXPLANATION.md](../TECHNICAL-EXPLANATION.md) with raw `result.json` UUIDs and build/network assumptions. |

[source-before.log](../evidence/step-05/source-before.log) contains the pre-fix executable failures, followed by a Windows temp-directory cleanup error after observations. The replay on corrected source exited 0. [reviewed-changes.diff](../evidence/step-05/reviewed-changes.diff) records implementation and doc diffs from the verification pass. Prior milestone artifacts are reconciled in [handoff.md](../evidence/step-05/handoff.md).

### Source to reward

For prompt retry, `inspect_repository` reads pinned Git metadata and parses `termui.prompt` plus native test nodes. `select_portfolio` selects the prompt family; missing AST anchors reject a candidate. The handler edits both overloads and the implementation in a detached base worktree, inserting budget validation and counting conversion and confirmation failures. The factory obtains the patch via `git diff` and checks both untouched and patched worktrees with native pytest. The packager emits five feature selectors, five selected regressions, the reference and the verifier. Docker `nop` cannot accept `max_attempts`. `oracle` applies the patch; the last permitted good input succeeds and a mismatched confirmation consumes a retry. Harbor recorded rewards of 0 and 1. Omitting only the confirmation increment made one of the five feature assertions fail with all five regressions still green, yielding **0.8** on the exported scorer. [mutation-retest.log](../evidence/step-05/mutation-retest.log) · [final-score-cases.log](../evidence/step-05/final-score-cases.log)

The five rule sets, instruction templates and feature-test templates are authored in advance. Git state, AST anchors, eligible regression nodes, applied patches, base/patched prechecks and rewards are computed against the input. The factory regenerates cleanly from empty output and targets these five families on Click `8.5.1`; a sixth family or different repo requires adding new rules/adapters. Keyword checks and public behavioral tests at the pinned base and upstream HEAD establish novelty at those revisions.

## Five-task result matrix

F/R are passed/selected feature and regression counts. Historical and Final columns record verified Harbor rewards; intermediate baseline-replay per-test outcomes are archived in [replay-per-test.json](../evidence/step-05/replay-per-test.json).

| Family | Final Harbor checksum prefix | Initial Baseline (`nop` / `oracle`) | Fresh final `nop` F, R, reward | Fresh final `oracle` F, R, reward |
|---|---|---|---|---|
| Mutex groups | `0554cb74f5f0` | 0 / 1 | 0/9, 5/5, **0** | 9/9, 5/5, **1** |
| Prompt retry | `19cc20f1d38c` | 0 / 1 | 0/5, 5/5, **0** | 5/5, 5/5, **1** |
| Group help | `7813c1018e5a` | 0 / 1 | 0/4, 5/5, **0** | 4/4, 5/5, **1** |
| Completion ranking | `75b9047f4e50` | 0 / 1 | 0/4, 5/5, **0** | 4/4, 5/5, **1** |
| Choice aliases | `b527b12a85ae` | 0 / 1 | 0/4, 6/6, **0** | 4/4, 6/6, **1** |

Per role, 26 features and 26 selected regressions were observed. Shared regressions are counted once per package that selects them. All selected outcomes occurred exactly once per trial with no skips or errors. Independent audit checks verified task name, Harbor checksum, completion, exceptions, agent, both rewards, summary, XML cases, stdout import and pytest exit. Full content SHA-256, full Harbor checksum, per-ID outcomes, failure messages and XML hashes: [original-per-test.json](../evidence/step-05/original-per-test.json) · [replay-per-test.json](../evidence/step-05/replay-per-test.json) · [final-per-test.json](../evidence/step-05/final-per-test.json).

- **Mutex groups** — Two format flags conflict, while one env-supplied flag works. Pinned `Option` rejects `mutex_group`. `test_mutex_group_rejects_shared_dest_feature_switches` covers `Command.parse_args / Option.consume_value`.
- **Prompt retry** — Mismatching confirmation consumes one attempt. Base `prompt` rejects `max_attempts`. `test_prompt_max_attempts_applies_to_confirmation_mismatch` covers `termui.prompt`.
- **Group help** — Ordered sections share one description column. Base initializer rejects `section_order` or `section`. `test_group_help_renders_ordered_sections_and_unassigned` covers `Group.format_commands`.
- **Completion ranking** — Opt-in order preserves ties, shell metadata and prefix filtering. Base rejects `rank_by_priority` and accepts unvalidated priority metadata. `test_completion_ranking_sorts_by_priority_with_stable_ties` covers `ShellComplete.get_completions`.
- **Choice aliases** — An alias returns the canonical Enum/string choice. Base `Choice` rejects `aliases`. `test_choice_aliases_respect_case_sensitivity_and_enum` covers `Choice.convert`.

| Family and run | `nop` trial UUID and raw JSON | `oracle` trial UUID and raw JSON |
|---|---|---|
| Mutex groups · Initial Baseline | [6523e708-8978-4137-99f1-a8b2c1b11d00](../runs/step03-batch-20261205-2210/harbor/click-mutex-option-groups/nop/2026-12-05__22-10-08/click-mutex-option-groups__QHZvRPN/result.json) | [33e7a26a-937d-4ea3-9c3a-cd148caaba44](../runs/step03-batch-20261205-2210/harbor/click-mutex-option-groups/oracle/2026-12-05__22-10-50/click-mutex-option-groups__Pbjee4E/result.json) |
| Mutex groups · Final Verified | [ce46cdda-e0cd-4ef6-aea1-da7a1b986769](../runs/judge-final/harbor/click-mutex-option-groups/nop/2026-12-06__10-12-35/click-mutex-option-groups__qtUFxNZ/result.json) | [566a56a8-66cd-44fd-91c0-8c3f2453ff7f](../runs/judge-final/harbor/click-mutex-option-groups/oracle/2026-12-06__10-13-38/click-mutex-option-groups__gsqnGdn/result.json) |
| Prompt retry · Initial Baseline | [0206a0f7-d31f-4d43-bb05-335078367f53](../runs/step03-batch-20261205-2210/harbor/click-prompt-retry-limit/nop/2026-12-05__22-11-43/click-prompt-retry-limit__nbM6TvH/result.json) | [b24886bd-cf61-4ea7-9764-880ffd94e8bd](../runs/step03-batch-20261205-2210/harbor/click-prompt-retry-limit/oracle/2026-12-05__22-12-23/click-prompt-retry-limit__ppMrA4M/result.json) |
| Prompt retry · Final Verified | [5905c08d-276a-46e8-a294-fb63d2397ca7](../runs/judge-final/harbor/click-prompt-retry-limit/nop/2026-12-06__10-14-44/click-prompt-retry-limit__piZ9ZYH/result.json) | [a20ee66a-71ce-4a88-bb28-6e5db8d6cdab](../runs/judge-final/harbor/click-prompt-retry-limit/oracle/2026-12-06__10-15-37/click-prompt-retry-limit__kZfRqnm/result.json) |
| Group help · Initial Baseline | [4fbeb4e8-b747-4199-ad7b-bd8fb7060a19](../runs/step03-batch-20261205-2210/harbor/click-group-help-sections/nop/2026-12-05__22-13-16/click-group-help-sections__ru9zsNu/result.json) | [6c1fd6ba-2a7e-48d9-a499-256add127f0b](../runs/step03-batch-20261205-2210/harbor/click-group-help-sections/oracle/2026-12-05__22-13-53/click-group-help-sections__rv2jUAT/result.json) |
| Group help · Final Verified | [248a8a92-798c-4580-b6d4-10a62170b85d](../runs/judge-final/harbor/click-group-help-sections/nop/2026-12-06__10-16-50/click-group-help-sections__CKpaJgX/result.json) | [444c2603-89c1-4dfd-89ec-91772248d995](../runs/judge-final/harbor/click-group-help-sections/oracle/2026-12-06__10-17-49/click-group-help-sections__TcdASD6/result.json) |
| Completion ranking · Initial Baseline | [430f0c86-c5ce-4bc8-9f52-34f623f58627](../runs/step03-batch-20261205-2210/harbor/click-completion-ranking/nop/2026-12-05__22-14-41/click-completion-ranking__keMdkXu/result.json) | [c1b9a037-e207-441f-84b9-54604a11b2d6](../runs/step03-batch-20261205-2210/harbor/click-completion-ranking/oracle/2026-12-05__22-15-19/click-completion-ranking__hyLZbNe/result.json) |
| Completion ranking · Final Verified | [a397a5bc-4727-41de-b166-952c379332c4](../runs/judge-final/harbor/click-completion-ranking/nop/2026-12-06__10-18-55/click-completion-ranking__SGeB4CY/result.json) | [876a9bf1-2937-4d05-98e2-f4ed4e0c6a0b](../runs/judge-final/harbor/click-completion-ranking/oracle/2026-12-06__10-19-51/click-completion-ranking__C6Kjcan/result.json) |
| Choice aliases · Initial Baseline | [b52d9020-88f5-454e-8973-9d21a1c953d6](../runs/step03-batch-20261205-2210/harbor/click-choice-aliases/nop/2026-12-05__22-16-09/click-choice-aliases__YFiFTkW/result.json) | [7ed0cc60-5e92-455c-bef7-2ad7e2d312e6](../runs/step03-batch-20261205-2210/harbor/click-choice-aliases/oracle/2026-12-05__22-16-50/click-choice-aliases__7bhU9t2/result.json) |
| Choice aliases · Final Verified | [5e81c536-6ee4-4004-8917-b56ac25262d1](../runs/judge-final/harbor/click-choice-aliases/nop/2026-12-06__10-21-19/click-choice-aliases__rsbbGd2/result.json) | [63f295b4-39e1-4a87-9503-778a4c4e86f2](../runs/judge-final/harbor/click-choice-aliases/oracle/2026-12-06__10-22-18/click-choice-aliases__MYvo5tP/result.json) |

## Commands and checks

Clean default Click suite: **2,356 passed, 102 skipped, 1 expected failure**, with 31,000 stress cases deselected ([click-suite.log](../evidence/step-05/click-suite.log)). Fresh native stress selection: **30,000 passed and 1,000 skipped**. Four processes ran all 31,000 distinct collected IDs ([click-stress-partitioned.log](../evidence/step-05/click-stress-partitioned.log) · [stress-evidence.zip](../evidence/step-05/stress-evidence.zip)). All five final technical packages passed official grading with independent test outcomes. Two supplementary mutex smoke paths each ran a separate `nop`/`oracle` pair: the [fresh validate CLI](../evidence/step-05/extra-runs/validate/batch-index.json) and a [count-one generation from a path with spaces](../evidence/step-05/extra-runs/one-task/batch-index.json).

Each command record below contains its actual working directory, executable, argument list, start time, exit code and elapsed seconds (`mutation.xml` holds mutation pytest results).

| Exact command record | Exit | Seconds | Output |
|---|---:|---:|---|
| [bad-count.json](../evidence/step-05/bad-count.json) | 2 | 2.42 | [bad-count.log](../evidence/step-05/bad-count.log) |
| [check-final.json](../evidence/step-05/check-final.json) | 0 | 2.52 | [check-final.log](../evidence/step-05/check-final.log) |
| [check-original-replay.json](../evidence/step-05/check-original-replay.json) | 0 | 3.28 | [check-original-replay.log](../evidence/step-05/check-original-replay.log) |
| [click-stress-partitioned.json](../evidence/step-05/click-stress-partitioned.json) | 0 | 355.38 | [click-stress-partitioned.log](../evidence/step-05/click-stress-partitioned.log) |
| [click-stress.json](../evidence/step-05/click-stress.json) | 4294967295 | 1191.87 | [click-stress.log](../evidence/step-05/click-stress.log) |
| [click-suite.json](../evidence/step-05/click-suite.json) | 0 | 26.86 | [click-suite.log](../evidence/step-05/click-suite.log) |
| [create-click.json](../evidence/step-05/create-click.json) | 0 | 27.14 | [create-click.log](../evidence/step-05/create-click.log) |
| [create-harbor.json](../evidence/step-05/create-harbor.json) | 0 | 26.70 | [create-harbor.log](../evidence/step-05/create-harbor.log) |
| [docker-compose.json](../evidence/step-05/docker-compose.json) | 0 | 1.21 | [docker-compose.log](../evidence/step-05/docker-compose.log) |
| [docker-context.json](../evidence/step-05/docker-context.json) | 0 | 0.40 | [docker-context.log](../evidence/step-05/docker-context.log) |
| [docker-info.json](../evidence/step-05/docker-info.json) | 0 | 5.24 | [docker-info.log](../evidence/step-05/docker-info.log) |
| [extra-pairs.json](../evidence/step-05/extra-pairs.json) | 0 | 6.54 | [extra-pairs.log](../evidence/step-05/extra-pairs.log) |
| [final-factory-tests.json](../evidence/step-05/final-factory-tests.json) | 0 | 3.18 | [final-factory-tests.log](../evidence/step-05/final-factory-tests.log) |
| [final-family-probes.json](../evidence/step-05/final-family-probes.json) | 0 | 3.77 | [final-family-probes.log](../evidence/step-05/final-family-probes.log) |
| [final-five.json](../evidence/step-05/final-five.json) | 0 | 654.60 | [final-five.log](../evidence/step-05/final-five.log) |
| [final-score-cases.json](../evidence/step-05/final-score-cases.json) | 0 | 0.73 | [final-score-cases.log](../evidence/step-05/final-score-cases.log) |
| [fresh-check-archived.json](../evidence/step-05/fresh-check-archived.json) | 0 | 5.45 | [fresh-check-archived.log](../evidence/step-05/fresh-check-archived.log) |
| [fresh-cli-help.json](../evidence/step-05/fresh-cli-help.json) | 0 | 0.82 | [fresh-cli-help.log](../evidence/step-05/fresh-cli-help.log) |
| [fresh-click-import.json](../evidence/step-05/fresh-click-import.json) | 0 | 1.85 | [fresh-click-import.log](../evidence/step-05/fresh-click-import.log) |
| [fresh-harbor-version.json](../evidence/step-05/fresh-harbor-version.json) | 0 | 6.30 | [fresh-harbor-version.log](../evidence/step-05/fresh-harbor-version.log) |
| [input-revisions.json](../evidence/step-05/input-revisions.json) | 0 | 0.18 | [input-revisions.log](../evidence/step-05/input-revisions.log) |
| [input-status-final.json](../evidence/step-05/input-status-final.json) | 0 | 0.15 | [input-status-final.log](../evidence/step-05/input-status-final.log) |
| [inspect-final.json](../evidence/step-05/inspect-final.json) | 0 | 3.05 | [inspect-final.log](../evidence/step-05/inspect-final.log) |
| [inspect-original-replay.json](../evidence/step-05/inspect-original-replay.json) | 0 | 3.42 | [inspect-original-replay.log](../evidence/step-05/inspect-original-replay.log) |
| [install-click.json](../evidence/step-05/install-click.json) | 0 | 48.55 | [install-click.log](../evidence/step-05/install-click.log) |
| [install-factory-original.json](../evidence/step-05/install-factory-original.json) | 0 | 22.39 | [install-factory-original.log](../evidence/step-05/install-factory-original.log) |
| [install-harbor.json](../evidence/step-05/install-harbor.json) | 0 | 402.91 | [install-harbor.log](../evidence/step-05/install-harbor.log) |
| [install-judge.json](../evidence/step-05/install-judge.json) | 0 | 45.87 | [install-judge.log](../evidence/step-05/install-judge.log) |
| [judge-units.json](../evidence/step-05/judge-units.json) | 0 | 3.42 | [judge-units.log](../evidence/step-05/judge-units.log) |
| [mutation-retest.json](../evidence/step-05/mutation-retest.json) | 0 | 6.72 | [mutation-retest.log](../evidence/step-05/mutation-retest.log) |
| [original-checker.json](../evidence/step-05/original-checker.json) | 0 | 4.40 | [original-checker.log](../evidence/step-05/original-checker.log) |
| [original-factory-tests.json](../evidence/step-05/original-factory-tests.json) | 0 | 1.29 | [original-factory-tests.log](../evidence/step-05/original-factory-tests.log) |
| [original-five.json](../evidence/step-05/original-five.json) | 0 | 669.62 | [original-five.log](../evidence/step-05/original-five.log) |
| [original-input-git.json](../evidence/step-05/original-input-git.json) | 0 | 0.17 | [original-input-git.log](../evidence/step-05/original-input-git.log) |
| [original-input-path.json](../evidence/step-05/original-input-path.json) | 0 | 2.36 | [original-input-path.log](../evidence/step-05/original-input-path.log) |
| [original-pytest.json](../evidence/step-05/original-pytest.json) | 1 | 0.27 | [original-pytest.log](../evidence/step-05/original-pytest.log) |
| [original-scorer.json](../evidence/step-05/original-scorer.json) | 1 | 0.23 | [original-scorer.log](../evidence/step-05/original-scorer.log) |
| [package-layout-after.json](../evidence/step-05/package-layout-after.json) | 0 | 0.75 | [package-layout-after.log](../evidence/step-05/package-layout-after.log) |
| [package-layout-before.json](../evidence/step-05/package-layout-before.json) | 0 | 0.92 | [package-layout-before.log](../evidence/step-05/package-layout-before.log) |
| [pip-versions.json](../evidence/step-05/pip-versions.json) | 0 | 1.55 | [pip-versions.log](../evidence/step-05/pip-versions.log) |
| [platform.json](../evidence/step-05/platform.json) | 0 | 0.96 | [platform.log](../evidence/step-05/platform.log) |
| [preflight-archived.json](../evidence/step-05/preflight-archived.json) | 0 | 2.45 | [preflight-archived.log](../evidence/step-05/preflight-archived.log) |
| [preflight-count-one.json](../evidence/step-05/preflight-count-one.json) | 0 | 211.76 | [preflight-count-one.log](../evidence/step-05/preflight-count-one.log) |
| [preflight-final.json](../evidence/step-05/preflight-final.json) | 0 | 2.24 | [preflight-final.log](../evidence/step-05/preflight-final.log) |
| [preflight-test.json](../evidence/step-05/preflight-test.json) | 0 | 2.28 | [preflight-test.log](../evidence/step-05/preflight-test.log) |
| [source-after.json](../evidence/step-05/source-after.json) | 0 | 10.74 | [source-after.log](../evidence/step-05/source-after.log) |
| [source-fingerprints.json](../evidence/step-05/source-fingerprints.json) | 0 | 2.11 | [source-fingerprints.log](../evidence/step-05/source-fingerprints.log) |
| [upstream-behavior.json](../evidence/step-05/upstream-behavior.json) | 0 | 8.77 | [upstream-behavior.log](../evidence/step-05/upstream-behavior.log) |
| [validate-final-mutex.json](../evidence/step-05/validate-final-mutex.json) | 0 | 119.84 | [validate-final-mutex.log](../evidence/step-05/validate-final-mutex.log) |
| [weak-reference.json](../evidence/step-05/weak-reference.json) | 1 | 1.30 | [weak-reference.log](../evidence/step-05/weak-reference.log) |

## Limitations and handoff

Evaluate [the final five packages](../runs/judge-final/packages), [their raw trials](../runs/judge-final/harbor), [the judge runbook](../README.md), [the technical explanation](../TECHNICAL-EXPLANATION.md), and [AUDIT.md](AUDIT.md). All 884 original file digests recorded in [original-files.csv](../evidence/step-05/original-files.csv) remained unchanged during verification.

The technical evidence covers the default and selected Click behavior described above. Harbor builds used available caches and the Windows Docker Desktop Linux container engine; cold-cache installation on another network, native POSIX host execution, and optional external model API execution remain outside observed coverage. Archived raw JSON logs under `evidence/` preserve historical host paths for provenance, while portable batch indexes use project-relative paths. Only walkthrough video creation and portal upload remain with the participant.
