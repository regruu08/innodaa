# Factory architecture

Use a Python CLI outside the Click input clone, Git worktrees for independent candidates, pytest inside the task image, and an installed Harbor 0.25.x CLI on the Docker host. Keep provider calls in the generation process. Offline package grading needs only the package and its prepared environment. Use normal files for packages and per-run evidence.

## Proposed CLI to implement

    python -m factory generate --repo ../click --base <sha> --count 1 --out runs/pilot
    python -m factory generate --repo ../click --base <sha> --count 5 --out runs/final
    python -m factory validate --task <package> --out <fresh-evidence-dir>

Generate should return the requested number of independently accepted packages or exit nonzero with reasons and accepted count. Validate should rerun an existing package without regeneration or model calls. Output directories retain distinct run IDs so a rerun preserves earlier evidence.

## Generation logic

1. Check the clone, resolved commit, license, test command and clean baseline. Record both base and inspected upstream HEAD. Build candidates in fresh detached worktrees; keep source checkout intact.
2. Read public APIs, nearby tests, docs and changelog. Ask the generator for a user scenario, proposed behavior, boundary, preservation rule, candidate code locations and regression targets. Compare against the base, upstream implementation and already accepted scenarios. Record search terms, references and the decision.
3. Generate the standalone instruction with externally observable acceptance criteria. Generate a reference patch and separate behavioral tests from the spec. Keep the test assertions independent of private helper names or exact patch text. Make the feature tests collect on the clean base.
4. Package candidates, run the Harbor matrix, save logs, reject failures and retry within a configured attempt and model budget. Record reasons and any manual fixes. Export only accepted packages. Ensure running the generator can produce fresh candidates beyond the submitted examples.
5. For variation, explore five different interaction types, e.g. flag co-occurrence, parent-to-child context propagation, conditional help grouping, deterministic completion ranking, or prompt retry behavior. These are research directions. Inspect existing Click support for each and replace collisions. For each accepted task explain which user decision, state transition or output changes.

## Package contract

| Relative path | Contents |
|---|---|
| instruction.md | Complete solver-facing requirements with examples, edge cases and preservation rules |
| task.toml | Harbor 0.25.x task config and organizer metadata including repo, license, full base_commit. Verify the metadata table against the installed schema or organizer template. |
| environment/Dockerfile | Rebuild declared repo at exact SHA with its test dependencies. Keep hidden tests and patch outside the starting image. |
| solution/ | Reference code patch plus oracle entry point that applies it cleanly |
| tests/ | Offline feature tests, verifier entry point, original regression selectors, fail_to_pass.json and pass_to_pass.json |

Use the installed 0.25.x distribution/examples to resolve entry point names, permissions, mounted paths and reward-file location before templating. The public [Harbor task reference](https://docs.harborframework.com/tasks/overview) is supplementary and may describe a different version.

**Verifier.** Collect exact, unique pytest node IDs. Require nonempty manifests. If any selected regression fails, reward is 0. Otherwise reward is passing feature IDs / total feature IDs. A clean baseline must fail every new feature check for the specified behavior while all selected original regressions pass. The oracle must pass both groups. Detect collection failures, unexpected skips, wrong checkout, missing results or null reward as invalid runs. Write observed counts and reasons. Never infer the reward from the agent name.

**Worked candidate.** Suppose the proposed API lets a CLI author require exactly one of two input flags. Test neither flag, both flags, each valid single flag, and a command without the new rule. Verify support and novelty before using this idea. Nop should violate the new feature assertions, while the original regression suite stays green. With the patch applied, all selected tests must pass. A weakened implementation that checks only the “both” case should fail the “neither” test. If Click already provides the complete behavior, discard the candidate.
