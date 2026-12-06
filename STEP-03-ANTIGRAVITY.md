# Step 3 of 6 · Generate and prove five distinct Click tasks

**Outcome.** Run the factory from an empty batch output directory against one clean Click commit. Deliver five accepted independent Harbor packages, ten official trial results and a concise report that a reviewer can trace back to the code and logs.

## Start from the pilot

Read Participant-Guide.pdf, the latest STEP-02-REPORT.md, the actual factory entry points and the batch skill. The pilot was reported as click-mutex-option-groups, Click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1, Harbor 0.25.0, local AST generation, nine feature and five regression tests. Confirm against local artifacts. The pilot totals describe that task only. Choose coverage for each new task according to its requirements.

Start with the same local AST route that worked in Step 2. An LLM key is optional. Honor existing provider settings and event quotas if the participant already chose a model. Reuse the actual code, CLI, scorer and packager in this workspace. Keep the original pilot, evidence and input clone intact. Record the clean base, baseline evidence and currently inspected upstream SHA.

## Generate five using one strategy

1. Read step-03/CANDIDATES.md. Propose one batch portfolio. For each candidate, record the user's problem, public observable change, enabling condition, boundary case, past behavior to preserve, and where base/upstream behavior was checked. Reject proposals that already exist upstream, address only a bug, or merely rename an earlier task.
2. Inspect the existing CLI and generator. Separate repo-derived inputs (supported API shapes, nearby symbols and collected native tests), the chosen behavior rule, and reusable task construction. Parameterize actual behavior, not just prose. Each feature family can have its own domain logic. The normal generate command must inspect the repository and produce a consistent instruction, patch and tests. Five stored ready-made patches or copied task folders do not demonstrate reusable generation. Document where each decision is made. Use the same packager, scorer and validation path for all candidates.
3. Include the mutex pilot family once as one of the five. Generate it through the normal batch command. Start every candidate at the same unmodified base in its own working directory. Avoid patch stacking. A single-family replay with five labels is a failed variation check.
4. Run generate with a fresh output directory and record the literal command, tool version, options, stdout, elapsed time and exit code. Example CLI, with paths replaced for this workspace:

       python -m factory generate --repo "<clean-click-clone>" --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --count 5 --out "<fresh-batch-dir>"

   If the existing CLI supports separate generation and validation, its pilot mode with --no-run-harbor is fine for generation. Run the complete validation phase before counting accepted tasks. Use a unique attempt directory, bounded retries and honest rejection reasons. A partially generated batch can be resumed without overwriting earlier evidence. If work requires fixes, repair the generator or template, regenerate affected outputs through the CLI and preserve failed attempts.
5. Keep the official package shape from Step 2. Include exact base and license, solver instructions, native tests and both test-ID manifests, clean Dockerfile and reference patch/entry point. Verify a real reference patch exists, applies cleanly and implements the new public behavior. Keep verifier and solution outside the starting image. Tests run offline and the imported Click path must point to the package checkout. The base must collect new tests successfully.
6. Inspect all ten distinct task pairs for overlap. A short five-row behavior matrix plus pointed notes on any close pair is sufficient. Explain what a correct implementation must do differently and which test exposes that difference. Revisit superficial variation. A local AST generator can be deterministic while still deriving tasks from the repo. Demonstrate reproducibility by documenting its inputs and commands.

## Grade the final packages

For each immutable final package, run the existing Step 2 static package checker plus one official nop and one oracle trial using the same Docker definition. Where validate already runs both, reuse its underlying fresh Harbor results. For every package verify that the recorded IDs, outcomes and content digests match. Carry the original, graded pytest outcomes through to the host. See step-03/EVIDENCE.md for an included checker and the native JUnit option.

    harbor run -p "<task>" -a nop -k 1 -o "<fresh-nop-job-dir>" --no-delete -y
    harbor run -p "<task>" -a oracle -k 1 -o "<fresh-oracle-job-dir>" --no-delete -y

Nop must fail all selected new feature tests for the intended missing behavior while all original selected regressions pass. Oracle must pass both groups. Expected rewards are 0.0 and 1.0, respectively. For other submissions, keep the guide's scoring: any failed regression gives zero, otherwise use the passing-feature fraction. Inspect at least one actual missing-behavior failure per task and investigate any other suspicious failure. An environment or collection error, missing selector, unexpected skip or null reward invalidates the affected evidence.

If a package changes, rerun both trial roles on its final content. If a change to shared code affects all generated packages, re-generate and revalidate every affected package. Save elapsed times, accepted/rejected attempts and manual interventions. Recommended quality evidence: in a disposable copy try one plausible incomplete solution for a new family and show which boundary assertion catches it. Label any synthetic scorer tests separately.

## Finish this milestone

Save five inspectable packages and an evidence directory under a unique run ID. Include the compact batch index, raw Harbor trial results, per-test logs, both generation and validation commands, and STEP-03-REPORT.md using the supplied outline. Mark the batch complete only after reviewing all five behaviors and ten successful trial outcomes. Distinguish an incomplete run from a measured failure. Keep the clean Click checkout and pilot evidence untouched. In Hinglish report the five task names, actual results, evidence paths, remaining blockers and readiness for Step 4. Leave the submission video, final independent audit and upload to their milestones.
