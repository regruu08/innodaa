# Click Factory audit and upgrade plan

15 December 2026 · Base revision `f91898f` · Innodata Track 1

**Result.** All five fresh tasks passed both official Harbor 0.25.0 checks. The run took 896.7 seconds on Windows with Linux containers. See the [trial IDs, XML hashes and rewards](validation.json) and the [captioned workbench walkthrough](walkthrough.mp4). The recording condenses waits and shows local generation followed by archived verification. The CLI performed the separate Docker run.

## What the factory does

The input is a clean Pallets Click 8.5.1 checkout at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. The factory locates source symbols, collects regression candidates and checks target keywords against the base and a fetched upstream revision. It builds patches, tests and instructions from five authored feature families. It exports a standalone Harbor folder for each and checks the baseline and patched results against per-test manifests. FastAPI serves an optional evaluator for those Click tasks.

The browser opens the preserved December 6 archive. Generate task runs local pytest on the base and on the exported patch. A separate CLI run evaluates the packages in Docker. The only package file that changed in the fresh five compared with the December 6 exports was `tests/score_results.py`. The previous exports and their raw results remain together in [judge-final](../runs/judge-final). The new run used upstream `656c391b60c93f2cb052967f7e9c66a8d678900d`. Its raw files remain in the local, ignored `runs/audit-dec15/` directory.

## Audit scope

The starting inventory contained 757 tracked files, including 719 in runs and evidence. Automated checks read the tracked files, parsed Python, JSON, TOML and XML, tested the evidence ZIP and checked local documentation links and common credential patterns. Manual review concentrated on the guide, generation, grading, web, packaging and delivery paths. This is a combination of automated and targeted manual review. It does not certify every archived log line, third-party dependency or binary. Local caches, virtual environments and temporary clones are excluded from delivery.

## Implemented steps and acceptance checks

| Step | Finding and change | How to check |
|---|---|---|
| 1. Pin the input | A missing upstream ref could look like a clean novelty result. Require the supported base, a clean tree and an upstream ref for generation. Use case-insensitive target searches. | Inspect the revision and check each family before generation. |
| 2. Bind results to packages | The web verifier computed a digest without matching the recorded task identity. Recompute Harbor's directory hash for plain exports and compare name, hash, role, rewards, summary and XML. | Change an instruction, trial name, summary or reward in a disposable copy. The new tests require rejection. |
| 3. Tighten scoring | An unrelated JUnit class with a matching file attribute could stand in for a selected test. A failed regression or invalid run could count as a mutation catch. | Require exact identities, valid results, zero regression failures and the expected pytest exit. Run all five controls. |
| 4. Test the export | The live path applied the source edit twice. It now runs the actual exported diff and keeps executable ZIP permissions. | Check the streamed run, download the ZIP and inspect its contents. |
| 5. Limit exposure | Inspection lacked throttling. Raw forwarded headers influenced the client key. Public errors and process output could contain host paths. | Test the shared rate limit, client identity, foreign stream request, error redaction and static policy. Temporary ZIPs are private to the process. |
| 6. Isolate credentials | Default generation could invoke a provider based on ambient keys. Deployment put a token in a command argument. | Local review is the default. Explicit providers use request-only credentials. Known provider keys are removed from pytest environments. Space sync uses Git askpass. No remote deployment was run. |
| 7. Rebuild the workbench | Repeated action panels obscured which results were live. | Switch between five tasks, inspect instructions and diffs, compare outcomes, and switch back to the archived run. CSS, JavaScript and SVG are local. |
| 8. Deliver and reproduce | The delivery builder skipped the application and container files. CI could skip its live integration test. | Include runtime files, exclude transient runs, install a pinned Click checkout in CI and run the Chromium check. |

## Observed results

| Family | Feature tests | Regressions | Docker nop / oracle | Local mutation reward |
|---|---:|---:|---:|---:|
| Exclusive options | 9 | 5 | 0 / 1 | 0.777778 |
| Prompt retries | 5 | 5 | 0 / 1 | 0.8 |
| Help sections | 4 | 5 | 0 / 1 | 0.75 |
| Completion ranking | 4 | 5 | 0 / 1 | 0.75 |
| Choice aliases | 4 | 6 | 0 / 1 | 0.5 |

All 26 feature checks failed on the base and passed on the oracle. All 26 selected regression checks passed in both roles and for every mutation. Counts include repeated selectors across packages. Both five-task batches passed the standalone Harbor identity and raw XML checker.

- Project tests grew from 15 to 27 passing. Ruff lint and formatting, mypy and pip check passed. FastAPI telemetry and Harbor's checksum API emitted deprecation warnings.
- The default clean Click suite had 2,356 passes, 102 skips, one expected failure and 31,000 deselected stress cases. The stress suite was outside this rerun.
- Chromium exercised five widths from 320 to 1,400 pixels, task selection, keyboard tabs, dialogs, inspection, generation, ZIP download, mutation and verification. The non-root web image verified ten archived trials and generated a choice-alias task.
- pip-audit reported advisories for pip 25.3 in the Harbor environment. After upgrading pip in both local project environments, neither installed-package list returned a known advisory. This check covers the scanned Python versions and excludes the local project. It does not cover OS packages or future advisories.

## Reproduce

Follow the [environment setup](../README.md) and run the documented quality gates. Refresh the Click remote-tracking ref before checking novelty. Use a new output directory each time.

```sh
git -C ../click fetch origin main:refs/remotes/origin/main
python -m factory generate --repo ../click --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 5 --out runs/new-batch
python tools/check_batch.py runs/new-batch/batch-index.json
python -m uvicorn app.server:app --host 127.0.0.1 --port 7873 --workers 1 --no-proxy-headers
```

In another terminal, use a separate test environment with Playwright available.

```sh
python -m playwright install chromium --only-shell
python tools/browser_check.py
```

Build a delivery ZIP with `python tools/build_delivery.py ../click-factory.zip`. Choose a new filename. Archived logs contain historical absolute paths. Review those records before redistributing them outside the judging context.

## Next upgrades in priority order

1. **Broaden novelty checks.** Run the feature tests on a disposable upstream checkout as well as scanning names. Flag any passing feature for review. Keyword checks alone cannot rule out semantically equivalent behavior.
2. **Expand reference coverage.** Run the full native suite against each patched family in scheduled CI. Keep the shorter targeted set for interactive work. Record any new failure beside the corresponding patch.
3. **Separate long-running jobs.** Add cancellation and per-job isolation before scaling beyond one worker. Today a disconnected client can leave its job running until cleanup. Configure trusted proxy addresses at deployment if individual budgets are needed behind a shared proxy.
4. **Split the family module.** Move one family at a time behind the existing interface. Compare instructions, patches and manifests byte for byte and rerun both Harbor roles after each move.
5. **Make releases independently reproducible.** Pin container digests and a tested dependency lock, migrate from the deprecated Harbor checksum when the competition permits a version change, and recheck a cold build and the browser workflow on another OS.
