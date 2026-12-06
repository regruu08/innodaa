# Paste into Codex after the Antigravity build

Act as independent reviewer of this Innodata Track 1 submission. Use Participant-Guide.pdf as the authority and reproduce from a fresh checkout. First record the candidate submission revision and preserve its original artifacts and logs. Read setup instructions as a judge would. Check the pinned Click commit, license, clean state, complete baseline suite, exact Harbor 0.25.x version and Docker setup.

1. Run the documented generation command in a fresh output directory. Trace the input-to-output code and verify it generates tasks from the repo. Compare sample files to the generator and check for replayed fixtures or manually substituted outputs.
2. Review all five submitted packages separately. Inspect complete solver-facing instructions, clean image, full base SHA, independent patch, native pytest IDs, both manifests, template compatibility and oracle/verifier scripts. Map every acceptance criterion to an assertion and check that a legitimate alternative implementation could pass.
3. Compare feature behavior to the current upstream source/docs and pairwise across the five tasks. Record overlaps and evidence. Check new features and unchanged original regressions on the pinned base.
4. Independently rerun nop and oracle for each sample using BUILD-CHECKLIST.md. Log actual reward and per-test outcomes, original regression IDs, missing/skipped cases, and any environmental failures. Exercise partial-credit and regression-failure scoring in verifier tests. Try a plausible incomplete implementation on at least one task. Keep it in a disposable copy.
5. Check clean-machine instructions, keys, offline verification, model/tool disclosure, metrics, manual fixes and playable demo video. If the video has not been recorded, mark that deliverable pending.

Return a requirement-by-requirement verdict with PASS, FAIL or UNVERIFIED, evidence paths, five-task results, reproducible commands and prioritized blockers. Distinguish an environmental blocker from a product defect. Report the original verdict first. If asked to fix problems, work in a separate revision, explain the cause and rerun affected checks before changing verdicts.
