---
name: innodata-harbor-pilot
description: Build and verify one generated Click feature task for Innodata Track 1. Use for Step 2 pilot generation, Harbor 0.25.x nop/oracle runs, or diagnosing mismatched pytest and reward evidence.
---

# Innodata Harbor pilot

Read STEP-02-ANTIGRAVITY.md in the workspace root for the acceptance criteria and exact Harbor commands. Use the existing Step 1 report to find the working Docker context, Click clone and Harbor executable. Work outside the base checkout. Use a fresh detached worktree for each attempted patch.

## Generate
Connect the factory's normal generation entry point to real repo context. Show the command generating into an empty output directory. Design the public requirements before implementing tests. Confirm the feature is absent at the pin and upstream HEAD. Capture a concrete invocation, the expected behavior and a neighboring original regression. If a model-backed generator needs an API credential, read it from the authorized runtime environment. Keep verification offline.

## Check the exported package
From the workspace root, run the bundled read-only helper with a Python 3.11+ interpreter:
```
python .agents/skills/innodata-harbor-pilot/scripts/check_package.py "<exported_task_directory>"
```
It checks the kit's Linux package layout, expected base commit and pytest manifests. Record the printed content digest before, between and after the official trials. Keep logs outside the package. On any digest change, rerun both trials on the final package. The helper leaves the package untouched; its success only covers static checks.

## Diagnose from raw results
| Observation | What to inspect |
|---|---|
| Nop reports zero | Match every feature and regression ID to its pytest result. Check that failures demonstrate the requested missing behavior and all selected regressions pass. |
| Oracle fails while the patch applies | Inspect the imported click module path inside the container. Confirm that the patched checkout is what pytest imports. |
| Reward missing or null | Inspect Docker build/start, runner line endings, entry point paths, test collection and verifier output. Reproduce the actual failure and preserve the log. |
| Same test disappears in both runs | Compare manifests with collected IDs, parametrization and skips. Correct the selector or environment and repeat. |

Record the paths to the package, each trial's result.json, verifier logs and per-test outcomes in STEP-02-REPORT.md. If a required trial cannot run, record the specific blocker and complete independent checks. Keep five-task generation for the batch milestone.
