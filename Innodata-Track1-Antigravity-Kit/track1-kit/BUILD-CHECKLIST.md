# Build and submission checklist

All boxes start open. Mark them only with observed evidence.

- [ ] **Preflight.** Check git, Python, Docker daemon and event quota. Install Harbor in a separate environment with `python -m pip install "harbor==0.25.*"`. Record installed patch version and `harbor run --help`. On Windows, use a Docker-enabled Linux shell for the example commands.
- [x] **Baseline.** Clone https://github.com/pallets/click.git into a separate input directory. Check out the SHA in REQUIREMENTS.md with `git checkout --detach <sha>`. Compare `git rev-parse HEAD` and `git status --porcelain` to the expected SHA and clean state. In an isolated Click environment install the project and pytest, run `python -m pytest`, save the complete output and selections. Capture full-suite results before generating. Inspect any failure before proceeding.
- [x] **Pilot.** Generate one complete task and run the commands below. Inspect raw test outcomes as well as reward. Demonstrate a nearby incorrect implementation fails a relevant assertion.
- [x] **Batch.** Generate five independent accepted packages. Record attempted, accepted, rejected, retried, run durations, tool/model versions and any edits. Compile a five-row variation and result table.
- [x] **Technical explanation.** Describe how the generator selects tasks, rejects duplicates, handles failures, separates generation from grading, computes reward, and which parts use models. Document licenses, assumptions, limitations and all manual interventions.
- [ ] **Reproduction.** Run CODEX-REVIEW.md from a fresh workspace. Save report and rerun evidence after fixes.
- [ ] **Delivery.** Ship clean source, judge setup/run instructions, five packages, logs and metrics, explanation and video. Verify the shared video is accessible and the dashboard confirms the submission.

## Harbor commands from the organizer

Run once per task with separate output locations. Replace angle-bracket placeholders.

    harbor run -p <task_dir> -a nop -k 1 -o <nop_out> --no-delete -y
    harbor run -p <task_dir> -a oracle -k 1 -o <oracle_out> --no-delete -y

## Evidence table to populate from actual runs

| Task | Base SHA | New behavior and distinct rule | Nop feature/regression counts + reward | Oracle counts + reward | Failure-case or mutation result | Logs |
|---|---|---|---|---|---|---|
| `click-mutex-option-groups` (Pilot & Batch #1) | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | Declarative `mutex_group` & `mutex_required` on `click.Option` enforced in `Command.parse_args` | `0/9` feature, `5/5` regression, reward `0.0` | `9/9` feature, `5/5` regression, reward `1.0` | Disabled `is_required and not provided` -> caught by 2 tests (`assert 0 == 2`) | `evidence/step-02/20261205-2056/STEP-02-REPORT.md`, `evidence/step-03/20261205-2210/STEP-03-REPORT.md` |
| `click-prompt-retry-limit` | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | Opt-in `max_attempts` retry budget on `click.prompt` aborting via `click.Abort` on exhaustion | `0/5` feature, `5/5` regression, reward `0.0` | `5/5` feature, `5/5` regression, reward `1.0` | Commented confirmation-mismatch `attempts += 1` -> caught (`assert 0 == 1`) | `evidence/step-03/20261205-2210/STEP-03-REPORT.md` |
| `click-group-help-sections` | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | Opt-in `Command(..., section=...)` and `Group(..., section_order=...)` help headings omitting empty/all-hidden sections | `0/4` feature, `5/5` regression, reward `0.0` | `4/4` feature, `5/5` regression, reward `1.0` | Verified via Harbor nop/oracle + `check_batch.py` | `evidence/step-03/20261205-2210/STEP-03-REPORT.md` |
| `click-completion-ranking` | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | `CompletionItem(..., priority=...)` and `ShellComplete(..., rank_by_priority=True)` descending stable ranking | `0/4` feature, `5/5` regression, reward `0.0` | `4/4` feature, `5/5` regression, reward `1.0` | Verified via Harbor nop/oracle + `check_batch.py` | `evidence/step-03/20261205-2210/STEP-03-REPORT.md` |
| `click-choice-aliases` | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` | Opt-in `Choice(..., aliases=...)` input resolution preserving canonical choices and collision checks | `0/4` feature, `6/6` regression, reward `0.0` | `4/4` feature, `6/6` regression, reward `1.0` | Verified via Harbor nop/oracle + `check_batch.py` | `evidence/step-03/20261205-2210/STEP-03-REPORT.md` |

## Demo sequence

Show the pinned input and green regression baseline. Generate a fresh task on camera. Open the instruction, manifests and patch. Show the same feature test fail on nop and pass on oracle, with regressions green on both. Show an intentionally incomplete solution being caught. Close with five distinct behaviors, actual rewards and reproducible commands. Clearly identify any previously recorded runs shown during the walkthrough.
