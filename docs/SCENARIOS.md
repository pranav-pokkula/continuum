# Authoring a release rehearsal

From the checkout root, validate and analyze the built-in industrial scenario with Python 3.9 or newer. The host engine uses the standard library.

```sh
python3 -m engine scenario validate scenarios/examples/industrial.json
python3 -m engine plan scenarios/examples/industrial.json --bundle scenarios/fixtures/industrial
python3 -m engine plan scenarios/examples/relay.json --bundle scenarios/fixtures/relay
python3 -m engine explore scenarios/examples/relay.json --json
```

The first two plans with bundles use explicitly authored synthetic observations. The last command explores the graph without observations and exits 2 with an INCONCLUSIVE result. Exit codes for a release decision are 0 for PASS, 1 for FAIL and 2 for INCONCLUSIVE. Invalid inputs, an invalid evidence manifest or an unavailable execution prerequisite return 3 through the engine CLI. The doctor command delegates its status to the environment script.

## A version 1 scenario

Start from the two-service [relay example](../scenarios/examples/relay.json). Its store-and-forward queue can retain an envelope after an acknowledgment is lost. Replaying it succeeds only when the consumer can use its previous delivery journal. The [industrial example](../scenarios/examples/industrial.json) exercises service negotiation and migration of a temperature threshold instead.

| Field | Semantics |
|---|---|
| `format`, `revision`, `id`, `title` | Schema version 1, positive scenario revision, stable identifier and display name |
| `assumptions` | Scope, admissible recovery endpoints, fault model and operating conditions |
| `services` | Map from service to role, version-to-artifact catalog and dependencies |
| `checks` | Unique observation key with contract identifier and expected behavior |
| `states` | Map from state alias to complete semantic state and optional health probe |
| `initial`, `desired` | Starting state and required no-interruption terminal |
| `approved_recovery` | Allowed terminal states after at least one modeled interruption |
| `actions` | Engineer-controlled choices. Each declares the source, affected service, supported operation and all required environmental outcomes |
| `limits` | Maximum states (1–4096) and outcome edges (1–16384) materialized during breadth-first exploration |

Each state declares service versions, availability, logical communication state, canonical persistent contents or identifiers, workload inputs, active contracts, recovery operations, ordered history markers and remaining fault budget. `up` means available, `down` means the process stopped and `failed` means the service cannot satisfy its contract, including a running process reporting a schema error. State identity is SHA-256 over stable JSON of those semantic dimensions. Contract and recovery sets are sorted. Object key order and the evidence probe name do not affect the identity. Two aliases for one canonical state are rejected. PIDs, timestamps, unrelated file content and obsolete history markers are outside this abstraction. Keep every history distinction that changes a future contract or admissible action.

Every controllable action has one required `normal` outcome. Add an outcome for each required interruption at that action. A normal edge preserves the remaining fault budget. A fault consumes one unit. Every outcome has an independent observation key including the route and checkpoint being tested. An interrupted edge can PASS when the expected outage occurred. Continuation from its resulting state still has to satisfy the recovery policy. An interrupted state with a verified checkpoint alone cannot make the release green.

The supported operation names are `upgrade`, `rollback`, `migrate`, `restore`, `snapshot`, `restart` and `probe`. Supported event names are `normal`, `after_commit`, `failed_restart`, `ipc_loss`, `partial_write`, `terminated` and `recovery_failed`. These describe a finite graph. The native adapter implements only its registered industrial scenario and checkpoint sequences. Additional declarations can be explored offline. Adding a new executable workload requires a reviewed adapter with bounded process lifecycle operations and measured checks. The schema accepts artifact identifiers. Each adapter owns its deployment, startup, shutdown and workload deadlines. An imported scenario cannot supply shell commands, launch paths or arbitrary timeout settings.

## Choosing a policy

The planner first explores declared actions in a stable order. It then grows two sets of states backward from the desired release and approved recovery terminals. To enter the **verified** set, some engineer-controlled action must have a PASS for every required outcome, with every successor already in an earlier set. Initial, terminal and any explicitly declared intermediate health probes also require observations. Each chosen step has a positive rank strictly greater than the ranks of its successors. This makes progress checkable even when the input contains cycles.

The **possible** set admits UNKNOWN observations and budget frontiers in addition to passes. Membership only in the possible set yields INCONCLUSIVE. Exclusion even under these assumptions yields FAIL under the declared model. A failed initial health check yields FAIL. An unrelated unknown or failed alternative can coexist with a verified policy. Failed actions, uncertainty, available rank-decreasing alternatives and the selected policy remain visible. An approved recovery state has less fault budget than the initial state, so normal-only execution cannot terminate there. Recovery is defined by its verified terminal probe. An outage followed only by a restart, an unresolved loop, or engineering intervention has no implicit terminal status.

Example from the synthetic industrial rehearsal:

```text
upgrade-controller → upgrade-sensor → upgrade-config → take-snapshot → migrate
                                                                  ├ normal → desired (222, schema 2)
                                                                  └ after_commit → restore-and-rollback → restored (221, schema 1)
```

The release report includes the initial and desired state, content identities, endpoints of each branch, observation references, budget, coverage, counterexample traces and classification. `explored_states` counts modeled states inspected, including successors of failed checks. `evidenced_edges` counts conclusive PASS or FAIL observations among explored edges. Neither count estimates real-world deployment coverage. Failure traces use a shortest discovered prefix of conclusive edges to a failed contract. Each trace references measured edges. `observed_in_one_branch` includes ordered JSONL line references from one runner branch. `composed_from_observations` requires fresh execution to claim an independently reproduced sequence. An exported release report includes the bundle metadata, binary hashes and reproduction command.

## Binding evidence to a scenario

```sh
python3 -m engine evidence verify scenarios/fixtures/relay --json
python3 -m engine replay scenarios/fixtures/relay --json
python3 -m engine report scenarios/examples/relay.json --bundle scenarios/fixtures/relay --output /tmp/continuum-relay-report.json
```

`report --output` creates a new file. A bundle contains metadata, JSONL observations and a hash manifest over the complete flat directory. Metadata identifies the experiment, environment, artifacts, classification, completion, reproduction command and canonical scenario hash. Parsing rejects missing, added or modified artifacts, symlinks and oversized bundles. A complete native run must carry matching raw stdout, event index and build artifact identities. The industrial adapter rechecks measured process identities, installed versions, active schema, snapshot and telemetry against the declared target branch. Missing evidence, a context mismatch or an incomplete run cannot verify that measurement. Repeated measurements use FAIL before UNKNOWN before PASS. The manifest establishes integrity relative to its contents. Trust in whoever created it is a separate requirement.

A new author can copy the relay scenario, change its ID and revision, modify the workload, and add a new action with a unique check key. Run `scenario validate` and then `plan` without a bundle. Evidence from the old definition is rejected. Supply a new classified bundle bound to `engine.scenario.digest(scenario)`. Exploratory fixtures must use `synthetic_fixture`. `replay` reads saved observations. To rerun the native suite on the authorized target, use a fresh output directory:

```sh
python3 -m engine experiment run scenarios/examples/industrial.json --output .continuum/runs/new-native
python3 -m engine plan scenarios/examples/industrial.json --bundle .continuum/runs/new-native
```

The engine ships under [engine](../engine). The [host CI workflow](../.github/workflows/host.yml) runs without a proprietary SDK.
