# Evidence index

| Record | Origin and result |
|---|---|
| [QNX build receipt](evidence/build/qnx-x86_64.json) | Host cross-compilation with licensed QNX qcc GCC 12.2.0. Hashes for seven x86-64 QNX executables and build inputs. |
| [Host integration manifest](evidence/samples/host-industrial/manifest.json) and [44 raw events](evidence/samples/host-industrial/events.jsonl) | Actual macOS ARM64 processes, shared C application logic and Unix-domain sockets. Eight expected contract failures among 44 observations. Rollback fails at schema 2; restore recovers a healthy 2/2/1 release at schema 1. |
| [Frozen evaluation manifest](scenarios/evaluation/freeze.json) and [results](scenarios/evaluation/results.json) | Synthetic finite graphs. All 20 implementer-authored expectations matched. Baselines are compared in docs/VALIDATION.md. |
| [Fixture bundles](scenarios/fixtures) | Synthetic data for industrial and relay scenarios; labels are retained on replay. |
| [Native QNX acquisition](evidence/samples/qnx-industrial/manifest.json) and [raw events](evidence/samples/qnx-industrial/events.jsonl) | Genuine QNX 8.0.0 x86-64 execution. 44 rows, 36 PASS and 8 intentionally observed contract failures. Lines 21 and 37 show schema-2 rollback failure and healthy schema-1 recovery at identical service versions. |
| [Fresh native reproduction](evidence/reproduction/qnx-industrial/manifest.json) | Same binary identities and all 44 functional observations in a new working directory. Both manifests verify. PID and acquisition identity can differ. |

Verify host data with `python3 -m engine evidence verify evidence/samples/host-industrial`. Inspect it independently with `python3 native/tests/verify_run.py evidence/samples/host-industrial/events.jsonl`. Reproduction creates a new experiment ID and new process IDs. A matching semantic result need not have identical binary or event-file hashes.

Compare both native acquisitions with `python3 scripts/compare_runs.py evidence/samples/qnx-industrial evidence/reproduction/qnx-industrial`.

The [clean source checkout capture](evidence/reproduction/qnx-clean-worktree/manifest.json) reproduced all 44 functional events. The [completed workstation job](evidence/api/completed/manifest.json) and the [cancelled workstation job](evidence/api/cancelled/manifest.json) are separate QNX acquisitions. The latter contains a single observed event and a recorded cancellation; the release verdict is INCONCLUSIVE. The final demonstration shows recorded QNX observations, genuine workstation footage and actual checker output in a caption-led cut. [Production script](docs/DEMO_SCRIPT.md)

The [counter experiment](evidence/challenges/qnx-counter/events.jsonl) and its [fresh acquisition](evidence/challenges/qnx-counter-repeat/events.jsonl) each contain eight actual QNX trials. All returned −1 with errno 3 at the interrupted request. Blind retry after the increment produced two effects. Skipping before it left zero. Inspecting the restarted counter and replaying a preinstalled receipt-bearing request each produced one effect in both histories. All raw fields except the two process IDs matched across the acquisitions. Each run has its own manifest, experiment identity and record of the executable deployed.

[Counter inspection certificate](evidence/certificates/counter-diagnosis.json) · [Receipt certificate](evidence/certificates/counter-receipt.json) · [Industrial certificate](evidence/certificates/industrial.json) · [Synthetic mailbox certificate](evidence/certificates/mailbox.json). The [benchmark index](benchmarks/README.md) records the A–F experiment, oracle, source mutations, malformed candidates and optional selection comparison. Three separately collected QNX acquisitions reproduced the same eight counter outcomes, totaling 24 trials. The third bundle is preserved in [qnx-counter-film](evidence/reproduction/qnx-counter-film). Verify any two acquisitions with `python3 scripts/ambiguity.py compare FIRST SECOND`.

## Final edition

The third eight-trial native counter acquisition is preserved with its raw stdout, build receipt and manifest. The SQLite catalog has four native checkpoints, a full unfiltered stdout and a separate failed acquisition record. Deliberately rejected counter certificates are preserved for negative verification. [Third counter capture](evidence/reproduction/qnx-counter-film) · [Catalog acquisition](evidence/challenges/qnx-sqlite-catalog) · [Acquisition failure](evidence/acquisition-notes/sqlite-first) · [Invalid certificates](evidence/certificates/rejected)

Git conflict/abort: evidence/challenges/qnx-git-pick. Industrial schema pairing: evidence/challenges/qnx-industrial-pair and evidence/reproduction/qnx-pair-policy. Each contains the sealed raw transcript and build receipt. The first-acquisition witnesses are evidence/certificates/git-pick.json and industrial-pair.json. [Interpretation](docs/UNIFIED_EXPERIMENT.md)
