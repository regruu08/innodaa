# Innodata Track 1 · Antigravity build kit

Extract this folder, open it as the project workspace in Antigravity, start Docker, and paste MASTER-PROMPT.md into a new conversation. The included organizer PDF is the source of truth. This is a build brief. The implementation, generated packages and run evidence are produced during the build.

| Read | Purpose |
|---|---|
| REQUIREMENTS.md | Official constraints, repository audit and acceptance checks |
| ARCHITECTURE.md | CLI, task generation, package contract and grading |
| BUILD-CHECKLIST.md | Work order, test gates and demo handoff |
| MASTER-PROMPT.md | Instructions to execute the build in Antigravity |
| CODEX-REVIEW.md | Independent review prompt to use after the build |

**What you supply.** A machine running Docker with Git, Python and disk space for Harbor jobs. For a model-backed generator, provide an authorized model/API via an environment variable in the shell running the factory. Verify the event quota. An Antigravity chat session builds the program. The submitted program needs its own documented way to generate tasks when judges run it. Never include credentials in the handoff.

**What you submit.** The runnable factory, five generated packages, actual validation evidence, technical explanation and walkthrough video. Use your participant dashboard for the upload. Check its current form and closing time before uploading. Record and submit the video yourself using the verified build.
