# Technical explanation · Click Coding Task Factory

## Objective and scope

The factory builds packages for evaluating how coding agents implement new CLI behavior in Click. A judge can inspect a package, apply the reference solution and observe what the test suite accepts. The submitted evaluation has one input repository, one pinned base and five feature families. The official nop and oracle agents exercise the task verifier. They measure whether the task distinguishes missing and correct behavior. They do not measure a frontier coding model's pass rate.

## From source to task

The successful run was reported in local-ast mode. Describe the actual inputs to repo_inspector and the concrete information the synthesizer consumes. Trace one real family through the CLI, family specification, patch, instruction and tests. For example, follow the prompt retry budget from click.prompt to the rule for an invalid confirmation and the native test that observes the behavior. Identify the code that increments attempts, the terminal condition, and the preserved default behavior after reading the implementation.

Explain the design decisions: a common package builder and scoring path across families, independent tasks based at one commit, a detached or isolated working directory if verified, and offline grading with the repo's own pytest tests. Show what is authored in advance, what is derived from the target repository, and what would require new engineering to generalize. Link relevant source files/functions. Verify any claim about generated variation or arbitrary-repo support against the implementation.

## Demonstrated behavior and evidence

The table below transcribes the Step 3 handoff. Compare every row with the archived batch results and replace it with source-linked results before publication. Counts are passed / selected. A regression selected for multiple packages contributes to multiple task rows.

| Generated package | User-visible change | Nop features | Nop regressions | Oracle features | Oracle regressions | Reward nop / oracle |
|---|---|---:|---:|---:|---:|---:|
| click-mutex-option-groups | Reject conflicting CLI options in a declared group | 0/9 | 5/5 | 9/9 | 5/5 | 0.0 / 1.0 |
| click-prompt-retry-limit | Bound prompt attempts and abort at the configured limit | 0/5 | 5/5 | 5/5 | 5/5 | 0.0 / 1.0 |
| click-group-help-sections | Group visible commands under configured help headings | 0/4 | 5/5 | 4/4 | 5/5 | 0.0 / 1.0 |
| click-completion-ranking | Rank completion items by priority when enabled | 0/4 | 5/5 | 4/4 | 5/5 | 0.0 / 1.0 |
| click-choice-aliases | Accept input aliases while returning canonical choices | 0/4 | 6/6 | 4/4 | 6/6 | 0.0 / 1.0 |
| **Across five packages** | **10 trials** | **0/26** | **26/26** | **26/26** | **26/26** | |

For each row, add its instruction link, one differentiating input/output or boundary and the corresponding test ID from its package. Cite the recorded upstream search SHA and the compared source/docs for the novelty assessment. Two families change core.py; distinguish their observable outcomes (argument acceptance versus help formatting).

## Grading and a caught mistake

Each package pins the original Click source and supplies separate lists of feature and regression test IDs. Harbor runs the grader on the unchanged base, then in an independent oracle trial with the reference patch. The specified score is zero if any selected regression fails; otherwise it is the fraction of selected feature tests that pass. Missing or corrupted trial evidence requires diagnosis. Describe how the implemented scorer and batch checker handle these cases and link the relevant code and raw test logs.

In the reported prompt-retry mutation check, disabling the attempt increment on confirmation mismatch caused one test to fail and four to pass. Retrieve the test ID and actual assertion from 05-negative-control-prompt-retry.log. Explain what an end user would observe. Keep this disposable mutation distinct from the ten official Harbor trials.

## Repeatability, failures and trade-offs

Add the exact generator revision/fingerprint, Click and upstream SHAs, tested environments, commands, package fingerprints and index link. The final generation command reportedly took 456.17 seconds. Check the log scope before labeling it; quote it as one observed run with its environment. Review earlier failed or superseded attempts and cite at least one cause and repair if available. Record manual edits, including whether generation was rerun after a fix.

Bound the claims by what the run demonstrates: a fixed Click version, five implemented behavior families and selected regression cases. State how adding a new family, upgrading Click or evaluating another codebase would affect the strategy. Explain any assumptions about supported API shape, test discovery and offline fixtures after reviewing source.

## Tools, models and reuse

Record actual use of Antigravity during development, the reported local AST strategy during generation, Click/pytest for the target stack, Docker for isolation, and Harbor 0.25.0 for evaluation. Enumerate reused code, dependencies and licenses from the checked-out project. Record any development model ID that is known, or state that its ID was not recorded. Optional model-backed code paths deserve a separate label from the mode used by the five-task batch. Date any later Codex review when it is actually completed.
