---
name: innodata-submission-docs
description: Write and verify the judge-facing setup runbook and technical explanation after the Innodata Track 1 five-task Click batch.
---

# Document an accepted batch

Read STEP-04-ANTIGRAVITY.md and the two draft files under step-04/drafts/. Treat the local source, CLI, package metadata and raw Step 3 artifacts as the record. Trace each published result to its package and trial. Put runnable instructions in the root README and engineering reasoning in the technical explanation. Use the participant guide for what to disclose.

Use the existing Step 3 evidence checker first. If its audit(index) interface matches the supplied version, scripts/render_results.py can reuse it to print a Markdown results table linked relative to the destination document. Run it in the Harbor Python environment. If the participant changed the checker's interface, run the existing checker and construct the table from the verified index. Preserve all official run evidence.

For handoff distinguish checks you ran now, prior logged runs, and work reserved for Step 5. Validate local links and CLI syntax. Document the runtime API check as N/A for local-ast. Return the actual file paths and a Hinglish verdict.
