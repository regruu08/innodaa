# Click Coding Task Factory

This project generates feature-development tasks for AI coding agents from a pinned version of Pallets Click. Each task includes a solver instruction, a reference patch, native pytest checks and a Docker environment. The supplied batch covers five kinds of CLI behavior. Harbor grades each task on the original checkout and after applying the reference patch.

## Inspect the recorded batch

The reported five-task build is runs/step03-batch-20261205-2210. The evidence index connects each task directory to its two Harbor trial results. Start with the task instruction to see the assignment from the solver's perspective, then follow the index to see how it was graded.

Author action: replace these path statements with working relative links to the actual index, batch report, one example task and technical explanation. Confirm all four are part of the submission. Use the installed Harbor Python for the evidence checker. The recorded Windows layout suggests this command from the workspace root:

```powershell
& ".\.venvs\harbor\Scripts\python.exe" ".\.agents\skills\innodata-harbor-batch\scripts\check_batch.py" ".\evidence\step-03\20261205-2210\batch-index.json"
```

The recorded batch checker verified five package identities and ten trials against the test manifests. If the public submission uses another directory layout, update the example, keep the original run traceable and test the relocated links.

## Set up a fresh workspace

The accepted run used Click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1, Harbor 0.25.0 and a running Docker engine. Generation used the local AST mode. No external model key was used for this batch.

Author action: insert the real Python version(s), OS/shell, exact factory installation command from project metadata, Click test setup and separate Harbor installation steps. Include a way to obtain the factory source (or unzip the submission). Explain which directory and interpreter each command uses. The commands below acquire the input on first setup when the sibling click directory does not yet exist.

```powershell
git clone https://github.com/pallets/click.git "../click"
git -C "../click" checkout --detach cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
git -C "../click" rev-parse HEAD
git -C "../click" status --porcelain
docker info
```

## Generate and validate

Run from the factory root in the verified factory environment. Select an unused output directory for each run. Example batch invocation, adapted from the recorded command for portability:

```powershell
python -m factory generate --repo "../click" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --count 5 --out "./runs/reviewer-batch"
```

Author action: check the live CLI help and explain whether this command also starts grading, how the Harbor binary is located and how to run a one-task smoke test with a different output path. Insert a copyable validate invocation using a task produced by that workflow. Explain the generated package layout, trial logs, actual output markers, expected rewards and how to diagnose Docker/Harbor environment errors. Remove author notes from the judge copy.

## What to look for

On the original checkout, the new feature checks should fail for the missing behavior and all selected original regressions should pass. With the reference patch applied, all selected checks should pass. The technical explanation describes the scoring, five behavior families, generator design and evidence for a deliberately weakened solution.
