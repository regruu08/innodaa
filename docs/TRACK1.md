# Track 1 assessment · December 15, 2026

The factory generates and grades new Click features. Its original five outputs were reproducible but the feature ideas were fixed. The new version also composes features from rules. The scope is deliberately finite. Whether the tasks distinguish strong coding systems remains an open question.

## What the brief requires

The [public brief](https://hack2skill.com/event/innodata/?sectionid=6aee108b9be15aea67016065) describes a reusable strategy. The [participant guide supplied with this project](Participant-Guide.pdf) specifies **one** starting repository and **five** substantively different tasks. The choices are [Click](https://github.com/pallets/click), [Zod](https://github.com/colinhacks/zod) and [JsonCpp](https://github.com/open-source-parsers/jsoncpp). We selected [Click 8.5.1 at cf19179](https://github.com/pallets/click/tree/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). The example shopping cart in the event artwork illustrates a task package.

The following checks address the [published judging criteria](https://hack2skill.com/event/innodata/?sectionid=6aee18049be15aea6703ac81). They establish local engineering results only. The submission portal, any later private materials and the organizer's evaluation environment remain unverified.

| Criterion | Evidence | Limit |
|---|---|---|
| Implementation and repeatability | Both batches reproduced byte-identical packages in separate local and Docker-backed generations. The generator works without the archived results. | Requires a trusted clean Git checkout with the pinned revision and origin/main. |
| Task validity and tests | Real Click pytest selectors, public behavior, requirement mapping, base failures, reference passes, deliberate mistakes and regression checks. | A passing selection cannot cover all usage. |
| Meaningful variation | Five primary tasks span parsing, interactive input, help, completion and type conversion. An additional mode combines two targets, three transformations and five guards. | The 30 combinations share a sequence processing concept. Submit the broader five. |
| Originality | A scoped source check avoids unrelated changelog matches. All 211 feature selectors failed against [upstream snapshot 656c391](https://github.com/pallets/click/tree/656c391b60c93f2cb052967f7e9c66a8d678900d) with no unexpected passes. | An equivalent feature under a different API may exist. Review each new proposal manually. |
| Practical use | [Walkthrough](walkthrough.mp4), [source setup](../README.md), offline verifier and single-batch ZIP. | The browser runs local pytest. Fresh isolated Harbor trials require the CLI and Docker. |

## Primary five · Harbor 0.25.0 in Linux containers

Each row starts at the same commit. The base failed every feature selector, the reference passed every selector, and regression tests passed in both trials. Mutation scores come from separate local runs. All five mutations left regressions green.

| Task | Feature checks | Native regression checks | Deliberate mistake | Reward after mistake |
|---|---:|---:|---|---:|
| Mutually exclusive options | 10 | 5 | Ignore required groups | 0.80 |
| Prompt retries | 6 | 5 | Ignore confirmation mismatches | 0.67 |
| Help sections | 5 | 5 | Drop shared column alignment | 0.80 |
| Completion ranking | 5 | 5 | Bypass sorting | 0.60 |
| Choice aliases | 5 | 6 | Ignore aliases | 0.40 |

The reference for Choice now returns the original typed member even when a plain integer compares equal to an IntEnum. Additional cases exercise interactions in all five families. The complete default native test selection with each reference and its feature tests produced 2,361–2,366 passes per workspace, 102 skips, one expected failure and 31,000 deselected stress cases. These broader checks ran locally.

## How a new task is made

1. Inspect the pinned Click source and candidate native tests. Reject unsupported inputs. Select a family or a combination of rules.
2. For a composed task, select a repeated option or variadic argument. Keep first occurrences, merge adjacent duplicates or reverse the values. Then check a minimum, maximum, complete groups, sum or span. The seed repeats every 30 choices. A batch of five covers all five guards.
3. [The composer](../factory/composer.py) locates source edits with Python's AST and emits a public contract, reference changes and behavioral examples with expected values. The pipeline generates a patch from an isolated tree and writes a Harbor package with the full base SHA.
4. Execute the selected checks on the base and the patched tree. Reject missing, duplicate, skipped or errored selectors. A broken regression sets reward to zero. Otherwise the reward is the fraction of features passed.
5. Run nop and oracle in separate containers. Match package checksums and observed outcomes against the manifests. Keep the original JUnit output.

All 30 combinations were exercised locally. For each, six features failed and five regressions passed on the base, then all eleven passed after applying the patch. A second batch of **five** combinations (seed 8) also passed ten Docker trials. Together with the primary five this gives **20 trials**, ten rewards of 0 and ten of 1. [Results by selector](track1-results.json) include the package and JUnit hashes. [Original JUnit files](trials/) can be rescored by running `python -m pytest tests/test_trial_evidence.py`.

## Independent review and remaining risk

Three reviewers examined regeneration, task quality and the workflow from a clean extraction. Findings included a false novelty rejection, typed alias conversion, live test IDs left over from archived tasks, and ambiguity over which results to deliver. Fixes are in the generator, UI and export tool. A local cache write issue during concurrent tests was resolved by rerunning without the pytest cache. The precheck now runs both selections in one invocation per state.

Two other agents received separate clean Click trees and only their task instructions. We added the evaluation tests after the edits were complete. Both **prompt retries** and **compact variadic arguments with a maximum span** scored 1.0 locally (6/6 features and 5/5 regressions each). Access separation relied on instructions and separate folders on a shared host. These two attempts demonstrate solvability. They provide little evidence of difficulty or discrimination. A useful next evaluation would run several independent solvers across all five tasks with a fixed budget and report partial scores, missed cases and variation across attempts.

## Reproduce and export

Follow the [environment setup](../README.md). Use the Python environment with Harbor installed, a separate Click test environment and a fresh output path per command. Fetch upstream only from a trusted source before probing. These examples assume a sibling Click checkout.

```sh
python -m factory generate --repo ../click --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --count 5 --out runs/portfolio
python tools/check_batch.py runs/portfolio/batch-index.json
python tools/build_submission.py runs/portfolio submission.zip
python -m factory generate --repo ../click --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --compose --seed 8 --count 5 --out runs/composed
python tools/check_batch.py runs/composed/batch-index.json
python -m factory generate --repo ../click --base cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --provider local --recipe click-argument-compact-max-span --no-run-harbor --out runs/example
python tools/check_upstream.py --repo ../click --python .venvs/click/bin/python --out runs/upstream-check
```

On Windows the Click interpreter for the final command is `.venvs/click/Scripts/python.exe`. The ZIP builder accepts a completed primary five-task run and preserves the original logs, including host paths. It verifies contents before writing and will never replace an existing ZIP. Open `SUBMISSION.md` in the extracted copy. Its `runs/judge-final` holds the selected five, while the Git checkout retains the original December 6 sample there. Supplementary XML under `docs/trials` records the December 15 evaluation.
