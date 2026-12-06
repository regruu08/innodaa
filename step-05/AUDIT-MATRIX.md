# Review matrix · Innodata Track 1

Record the actual file and line or symbol for every finding. A proposed optimization has to identify a real cost, risk or user-facing limitation. If code already satisfies the requirement, check it off and preserve it.

| Area | Concrete review | Evidence |
|---|---|---|
| Source and target identity | Separate the factory revision from upstream Click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1. Confirm clean baseline, correct imported module, target language/runner and license. | Input clone status, baseline output, container import path |
| CLI and generator | Read --help, path resolution, counts, provider defaults, clean-output handling, failure reporting and retry limits. Verify 1/5 behavior; try a cheap invalid input and rerun into a disposable location. Check reuse/parallel writes where supported. | Actual CLI exit, stdout, fresh directory and manifest |
| Repository inspection and synthesis | Identify concrete AST/data inputs and output-affecting decisions. Inspect each family's assumptions and rejection criteria; test behavior if relevant symbols are missing in a disposable test fixture. | Source/fixture trace; distinctness and novelty notes |
| Five independent tasks | Each package starts from the clean pin, specifies an observable feature/change and covers an edge case and preservation rule. Review each solution patch for scope, public API consistency and unintended changes. | One row per family, source-to-instruction-to-test trace |
| Environment and packaging | Official Harbor metadata/scripts/manifests. Fresh working directory, shell script permissions/LF, path spaces, clean initial image, patch applies cleanly, verifier and reference appropriately separated. | Actual resources in extracted handoff + Harbor results |
| Verifier | Both lists nonempty and unique, correct pytest IDs including parameterized IDs, membership in the correct group, intended failures vs collection/infra errors. Score derives from observed outcomes. | Actual pytest records; fixture score cases 0/2, 1/2, 2/2 and failed regression |
| Real runs and reproducibility | At least one independent fresh nop/oracle pair per final task identity, failed runs retained, accurate times, no accidental reuse of archived evidence. Data read/write confined to intended outputs; check retesting after changes. | Five-row results matrix, commands, hashes and trial IDs |
| Docs and disclosures | Installation, prerequisites, tech choices, first run, provider, known development tools, limitations, reuse/licensing, manual interventions and proof-backed performance claims. | Links resolve in candidate distribution; commands tried |
| Handoff integrity | Required runs/ paths, verifier XML and hidden checker scripts included. Inspect index path portability, account-specific paths, credentials, logs containing secrets and permissions. Local provider should grade offline. | Archive manifest, content digest, extracted batch checker result |
| Maintainability | Review authored lines for duplication, confusing control flow, error handling, unnecessary coupling, timeouts and resource cleanup. Restrict changes to measurable correctness/reliability/maintenance gains. | Finding rationale, narrow diff, targeted regression test |

## Family-specific probes

| Family | Behavior to check using the actual instructions | Easy-to-miss case |
|---|---|---|
| Mutex option groups | Exactly one format when required, conflict with both | Optional groups, repeated same option, defaults and --help handling |
| Prompt retry budget | Final allowed attempt succeeds; limit exhausts as documented | Confirmation mismatch consumes an attempt, existing behavior without a cap |
| Group help sections | Correct membership and section order in --help | Hidden or unassigned commands, empty groups, unrelated invocation |
| Completion ranking | Priority order with documented opt-in | Equal-priority stable order, metadata preserved, disabled/default original order |
| Choice aliases | Alias maps to the canonical choice value | Canonical input, invalid input, ambiguity/case behavior per the task |

Score the requirements actually stated. Treat attractive extra behavior as an optional design note unless the requirement or native public contract demands it.

## Three specific morning-demo findings to reproduce

1. The scorer test command reportedly failed to find pytest by default in the Harbor venv. Check the actual documented interpreter and dependency spec. If needed, fix install instructions or the development dependency and prove the command works in that environment.
2. The README reportedly provides Windows paths. Verify the Windows route and write the Linux/POSIX equivalent needed by a Docker-based judging workflow. Only label an OS tested when a run actually occurred there.
3. The accepted batch reportedly resides under ignored runs/. A normal Git export may omit it. Test the exact transfer method, include the selected accepted batch and linked trial evidence, and validate the extracted candidate. Keep unrelated old runs out of the distributable where practical.

## Reference observations to check

Reported archived final batch is runs/step03-batch-20261205-2210. Reported feature/regression counts per task are 9/5, 5/5, 4/5, 4/5 and 4/6 in the family order above. Across packages that gives 26 feature checks and 26 selected regression checks per trial role. The fresh pre-audit demo generated one mutex task in local mode and reported 0/9 then 9/9 feature passes, with 5/5 regressions in each trial. These are project-reported comparator values, not Codex measurements. A discrepancy requires inspection, not forcing a match.
