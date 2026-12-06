# Track 1 specification and source audit

Source of record: Participant-Guide.pdf, Track 1 and shared submission rules. Page 1 covers scope and variation, page 2 the base and environment, page 3 packaging, grading and deliverables, page 4 model use. Organizers allow coding agents. Disclose tools, models, roles, assumptions and reused components in the technical explanation.

| Organizer requirement | Evidence to retain |
|---|---|
| Automated reusable generation from a local clone of one listed repo | Documented CLI and live generation from a clean input |
| Five distinct features or behavior changes on real, clean, green starting commits | Five independent packages, base SHA, upstream novelty notes and distinct behavioral rules |
| Reference implementation, precise requirements, new feature tests and existing regressions | Each package contains the Harbor files in ARCHITECTURE.md |
| Native stack and Harbor 0.25.x under Docker | Exact versions, image/build details, test IDs and real logs |
| Nop 0.0 and oracle 1.0 per package | Ten fresh job records with per-test outcomes |
| Offline tests that work without credentials | Reproducible local fixtures and verifier |
| Complete submission | Runnable source, setup, sample packages, run metrics/failures/manual fixes, technical report, walkthrough video |

Bug fixes are outside scope. Reject features already supported upstream. Mutation testing is strongly recommended. The organizer permits a choice of implementation language. Our design uses Python and a single pinned commit for all five tasks.

## Repository decision

| Allowed source inspected | Consequence for this build |
|---|---|
| [Click release configuration](https://github.com/pallets/click/blob/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1/pyproject.toml) | Selected. Python >=3.10, pytest test group, BSD-3-Clause. Public CLI behavior can be exercised through Click’s test runner. The default pytest configuration deselects stress tests. Record exactly which suites ran. |
| [Zod package manifest](https://github.com/colinhacks/zod/blob/main/package.json) | TypeScript workspace and Vitest. The inspected main branch uses nub although the guide gives pnpm examples. A Zod build would need the selected tag’s lockfile and package manager. |
| [JsonCpp build configuration](https://github.com/open-source-parsers/jsoncpp/blob/master/CMakeLists.txt) | C++ build with CMake, test options and post-build tests. Requires a compiler/build step before collecting native test results. |

Verified Click 8.5.1 resolves to [cf19179e8e2fd54c601378cec9e0d21bb12b6fb1](https://github.com/pallets/click/commit/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Release identity and configuration were inspected. Green baseline, feature novelty and Harbor results require execution during implementation.
