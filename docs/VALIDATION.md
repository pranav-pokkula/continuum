# Validation

The planner evaluation uses 20 authored finite-model cases with predeclared verdicts and frozen inputs. All 20 matched. Five cases warranted PASS, nine warranted FAIL and six warranted INCONCLUSIVE. These counts measure model-level behavior. Native execution requires a separately identified QNX bundle. See [the evidence index](../EVIDENCE_INDEX.md) for the current execution record.

## Reproduce on the host

Run in the checkout root with Python 3.9 or newer. The engine suite can run under standard-library unittest or pytest.

```sh
python3 -m unittest discover -s tests
python3 -m engine evaluate --json > /tmp/continuum-evaluation.json
cmp /tmp/continuum-evaluation.json scenarios/evaluation/results.json
sh native/tests/host-state.sh
```

The Python engine suite runs with the standard library. The complete release replay also uses Node.js and Chromium for the workstation and a C11 compiler for persistence tests. [Submission audit](SUBMISSION_READINESS.md)

One test compares the planner against enumeration of every positional policy on each of 200 seeded finite graphs. The reference implementation explores the whole outcome tree of each policy and rejects any reachable nonterminal cycle. Its separate pessimistic and optimistic passes produce the three-valued release result. The graph generator includes alternative control choices, healthy and failing observations, unknowns, cycles and one unit of fault budget. All 200 decisions agreed. This is an implementation cross-check by the same author. It gives no assurance for graph classes outside these tests.

A review of imported scenarios found that an explicitly assigned health probe on an intermediate state could be ignored. A regression case now injects a failing probe (FAIL), then removes its observation (INCONCLUSIVE). Both policy passes enforce the intermediate check. The original frozen examples contain no intermediate health probes, and their evaluation output remained byte-identical.

The held-out manifest binds the two scenario definitions, observation bundles and evaluation case file. The case file changes evidence, limits and operations, including removal of recovery, adding optional or unavoidable cycles, missing terminal health, corrupted initial health, and fault-free or truncated exploration. Inputs were frozen before the first evaluation and retained. The evaluation and algorithm were authored by the same team with knowledge of the intended policy. The cases are reproducible engineering examples. Generalization to an independent deployment remains unmeasured.

## Baseline comparison

Each method uses the same case input. “Unsafe accept” counts a PASS among the nine expected FAIL cases. “False reject” counts a FAIL among five expected PASS cases. “Definitive on unknown” counts either decisive result among six cases with insufficient evidence or exploration budget.

| Method | Matching verdicts / 20 | PASS | FAIL | INCONCLUSIVE | Unsafe accept / 9 | False reject / 5 | Definitive on unknown / 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Desired-release health probe | 7 | 18 | 1 | 1 | 8 | 0 | 5 |
| Declared dependency DAG | 5 | 20 | 0 | 0 | 9 | 0 | 6 |
| Path of normal cross-version observations | 12 | 13 | 4 | 3 | 5 | 0 | 3 |
| Shortest normal path with immediate rollback | 13 | 1 | 16 | 3 | 0 | 4 | 3 |
| Recovery-aware policy | 20 | 5 | 9 | 6 | 0 | 0 | 0 |

The dependency baseline checks named dependencies and whether a topological order exists. The cross-version baseline checks the two endpoint probes and a path of normal transition contracts. The rollback baseline extends that shortest path by requiring each modeled interruption to permit an immediate rollback to a verified known-good terminal. It misses both snapshot restoration and forward retry. It produced fewer unsafe acceptances than the other baselines and rejected four genuinely acceptable modeled policies. These implementations represent the specific algorithms described here. No competing products were measured.

## Coverage and limits

| Workload in the provided complete fixture | Declared states | Explored states | Conclusive edges | Normal sequence |
|---|---:|---:|---:|---|
| Industrial threshold controller | 11 | 11 | 11 / 11 | Upgrade controller, sensor and config, take snapshot, migrate |
| Store-and-forward relay | 6 | 6 | 5 / 5 | Upgrade consumer, then drain queue |

The table uses synthetic scenarios. The separately sealed [Darwin ARM64 process rehearsal](../evidence/samples/host-industrial) contains 44 observations from seven compiled host executables. The planner bound 11 of 11 modeled industrial edges with no context mismatch, rejected the two failure counterexamples, and selected the protected route with restoration after interruption. Verify this from the checkout:

```sh
python3 -m engine evidence verify evidence/samples/host-industrial
python3 native/tests/verify_run.py evidence/samples/host-industrial/events.jsonl
python3 -m engine plan scenarios/examples/industrial.json --bundle evidence/samples/host-industrial
```

The host service loop uses POSIX sockets. QNX kernel IPC and target lifecycle still require a QNX run. The industrial model's approved recovery returns to 221 with the old threshold. Its desired release remains 222 with schema 2 on the normal branch. Only the migration action models post-commit interruption. The relay remains a configurable host model with a deduplication journal and no native adapter. Additional arbitrary failure points, unlimited faults, independent workload integration and hardware timing are outside the validation.

The engine tests exercise strict scenario validation, unknown propagation, no-path detection, finite-progress policy ranking, canonical state identity, budget exhaustion, inconsistent repeated observations, contamination, digest mismatches, malformed files, report export, replay classification, and raw observation context. The POSIX C state test covers legacy and current thresholds, malformed records, supported recovery and controlled application checkpoints. Its transport omits QNX IPC. Separate native tests require the licensed target and authenticated loopback SSH.

[Case manifest](../scenarios/evaluation/freeze.json) · [Case definitions](../scenarios/evaluation/cases.json) · [Per-case results and effort](../scenarios/evaluation/results.json) · [Reference oracle](../tests/unit/test_engine.py) · [Baseline implementations](../engine/baselines.py)

## QNX validation and reproduction

The owner verified the public ED25519 fingerprint on the running serial console. The adapter used strict host-key verification and owner-authenticated SSH to identify QNX 8.0.0 x86-64. It deployed the seven cross-compiled artifacts with readback SHA-256 checks. The probe printed `CONTINUUM native environment probe`.

The primary and repeat runs used fresh, unique guest directories and immutable host output directories. Each captured 44 checked observations, including 36 contract PASS and eight intentional FAIL results. Both QNX runs exited 0, verified their manifests and agreed on all functional observations. Their run IDs and process IDs were allowed to differ. The planner covered 11/11 declared states and 11/11 modeled outcome edges. An exposed post-commit migration had no acceptable modeled continuation. The protected branch recovered at the explicitly approved 2/2/1 configuration.

A third acquisition from a temporary source checkout also produced all 44 observations and a PASS release policy. This test reused the previously compiled artifacts and approved SSH control connection. It used the current adapter and authentication script from the working tree on top of the recorded engine milestone. A separate real acquisition through the FastAPI job interface returned 44 events and PASS. Cancelling a subsequent API job after its first observation produced a sealed incomplete bundle and an INCONCLUSIVE release result. This tests cancellation while the transport and target are available.

```sh
python3 scripts/compare_runs.py evidence/samples/qnx-industrial evidence/reproduction/qnx-industrial
python3 native/tests/verify_run.py evidence/samples/qnx-industrial/events.jsonl
python3 -m engine plan scenarios/examples/industrial.json --bundle evidence/samples/qnx-industrial
```

The browser suite covers local API and read-only static modes, keyboard navigation, state history, raw observations, tamper detection, scenario editing, codelab and both new Passport cases. The API suite covers controlled job lifecycle and reported provenance.

The [recovery-under-partial-observation benchmark](../benchmarks/README.md) records the nine separately frozen cases, a 324-case exhaustive decision-table oracle and the adverse results. Cross-workload and native populations are identified in the [unified audit](SUBMISSION_READINESS.md).

## Developer adoption edition

Five allowlisted v1 Recovery Contracts drive recorded verification or serialized acquisition. Git conflict recovery and industrial schema pairing each have a native acquisition and a checked policy. The original release and belief planners retain their separate semantics. [Contract, commands and trust boundary](RECOVERY_CONTRACT.md) · [Industrial experiment and differential results](UNIFIED_EXPERIMENT.md)
