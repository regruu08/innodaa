# Batch evidence contract

The organizer requires five independently generated tasks and evidence from grading them. The supplied checker is an engineering aid for the Click/Harbor 0.25.0 route used in Step 2. It reads final packages and raw reports. It does not run Docker, inspect patch semantics or prove novelty.

## Use the scorer that already works

Keep the existing grader and its reward algorithm. To use the included checker, add pytest's built-in JUnit output to each **actual scored invocation** before generating the final packages. Preserve working directory, selectors, flags and return-code handling. For a verifier that executes two pytest processes the extra arguments can be:

    --junitxml=/logs/verifier/step3-feature.xml
    --junitxml=/logs/verifier/step3-regression.xml

Use one argument on the matching invocation. A single combined run can write step3-combined.xml. For one process per test, use unique step3-<sequence>.xml filenames per invocation. Write only scored cases to these files, with the default JUnit classname mapping and no custom prefix. Use normal expected assertions and inspect expected-failure markers so xfail/xpass cannot silently mask the graded behavior. If the scorer already captures equivalent raw per-test results, a small reader for that existing format is also valid. Document its field mapping and test it against the same rejection cases. XML is a tool convention, not an event deliverable.

## Index the actual trial folders

Copy step-03/batch-index.example.json to your evidence run as batch-index.json. Replace every placeholder with a real path. Use paths relative to the index for portability. Use the trial result.json that contains id, task_name, task_checksum, agent_info and verifier_result. The job-level summary has a different schema. For each trial preserve its verifier directory with step3-*.xml, stdout and raw assertions. Place the index outside the exported packages.

With the **Python interpreter in the working Harbor environment**, from the project root run:

    python .agents/skills/innodata-harbor-batch/scripts/check_batch.py "<path-to-batch-index.json>"

The checker loads each exported package through the installed Harbor Task class and obtains Harbor's own name and checksum. That checksum algorithm differs from the Step 2 static checker's content digest; compare each fingerprint only with the same algorithm. It checks five distinct packages, ten distinct completed trial IDs, matching package fingerprints, agent roles, raw reward values, and all expected pytest outcomes. It rejects missing/duplicate test records, wrong base SHA, stale results for another package, errors, skips and exception-bearing trials. A successful exit covers the evidence relationships it read. Separately inspect actual nop assertions, scope of regression tests, clean base, upstream novelty, variation, generator source and how each task was produced.

Use fresh directories for new generation attempts and official jobs. Log rejects, elapsed times and fixes. A candidate counts toward the batch once. If reviewers move the project, relative paths in the index should still resolve inside the collected submission artifacts.

## Diagnose the first failing layer

| Symptom | Check first |
|---|---|
| --count 5 emits fewer packages | Inspect candidate rejection records and accepted behavior families; extend or repair the repo-aware strategy. |
| Harbor rejects a task before execution | Compare task.toml, mounts, LF shell scripts and entry points with the working pilot. |
| Nop reward is 0 but a regression fails | Inspect raw assertion, docker image, selector and dependency setup. This trial cannot validate the clean baseline. |
| Oracle fails while the patch appears applied | Log the path of the imported click inside the container; verify the ref patch is applied to that checkout. |
| XML lists a missing or extra ID | Confirm rootdir, collected selectors, parameterized IDs and one output file per scored pytest process. |
| Checksum mismatch | Find a content change or a trial from a different package. Rebuild both roles on the final version. |
| Two packages have different hashes but the same feature | Rework the generator's candidate rules. Hash differences alone say nothing about meaningful variation. |

Harbor sources inspected for the pilot version: [trial result](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/models/trial/result.py), [package identity](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/models/task/task.py).
