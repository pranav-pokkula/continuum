# Acceptance specification

The original acceptance specification, retained with the source-to-verification mapping. See the [submission audit](SUBMISSION_READINESS.md) for current results.

| Gate | Acceptance observation | Primary check |
|---|---|---|
| A • Native | Cross-compile original code and observe separate service processes exchanging requests on QNX 8 x86-64 | Compiler identity, uploaded binary SHA-256, target uname, raw runner events |
| B • Recovery | Same installed versions can have different recovery prospects. A normal path whose interruption outcome lacks a verified continuation must be rejected or inconclusive | Native interrupted write, rollback and recovery observations, finite reachability tests |
| C • Product | A developer can validate, plan, inspect, explain and export a release decision | CLI, local API and keyboard-accessible UI workflows |
| D • Evidence | Missing, incomplete or modified observations cannot support a passing native verdict | Bundle verification, independent rerun, held-out synthetic graph evaluation and baselines |
| E • Reuse | Another topology can use the same engine without changes | Second scenario, classified by execution layer |
| F • Entry | Original source, dependency notices, reproducible installation, public repository, working tutorial URL and sub-three-minute public video | Owner review and publication |
| G • Claims | Every verdict identifies the scenario, assumptions, coverage, origin and reproduction route | Reports, audit and limitations |

A successful harness can include failed product contracts. A missing target or interrupted evidence transfer yields insufficient evidence. The known-good recovery policy must specify whether returning to a prior state is sufficient. Emulated process interruptions cannot establish physical power-loss behavior or hardware timing guarantees.

## Source-to-verification map

| Requirement | Implementation | How to inspect the evidence |
|---|---|---|
| Independent versioned services | native/services/main.c, ipc.c, workload.c; native/Makefile | evidence/build/qnx-x86_64.json verifies successful compilation. The two QNX captures contain distinct PIDs, version responses and checks. |
| Fresh state, migration and controlled interruption | native/services/state.c; native/runner/main.c and process.c | native/tests/verify_run.py checks the record and checkpoint across 44 expected observations. Host-run rows show the source logic on POSIX. |
| Same versions with different data | engine/scenario.py; industrial.json | Compare rollback.exposed and restored.health; tests/unit/test_engine.py checks that model identities differ. |
| Evidence-supported conditional policies | engine/planner.py, engine/native_adapter.py | Reference-oracle test and tests/unit/test_binding.py check termination, missing evidence, observed branch and record identity. |
| Frozen evaluation and baselines | engine/evaluation.py, engine/baselines.py | scenarios/evaluation/freeze.json and results.json; reproduce with python3 -m engine evaluate --json. |
| Integrity, immutable run history and replay | engine/evidence.py, scripts/qnx.py, scripts/host_rehearsal.py | tests/integration/test_evidence.py, manifest verification and new-directory acquisition. |
| Configurable secondary workload and strict validation | scenarios/examples/relay.json, engine/scenario.py | Fixture bundle and malformed input tests; the second topology uses the same planner. |
| Local orchestration and cancellation | backend/api.py, backend/jobs.py | backend/tests/test_api.py and test_jobs.py; cancellation and durable history use a local test child. Live guest cancellation was verified through the FastAPI job entry point. |
| Static presentation and tutorial | scripts/export_explorer.py, docs/codelab/index.html | Read-only catalog, bundled reports and codelab links can be checked from a local static server. |
| Competition and release provenance | AI_ASSISTANCE.md, LICENSE, THIRD_PARTY_NOTICES.md, scripts/audit_source.py | Review tracked-file audit, package notices, source exclusions and owner publication gates. |
