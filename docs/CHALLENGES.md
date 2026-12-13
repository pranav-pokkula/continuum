# Recovery with incomplete observations

A lost IPC reply can leave a client unsure whether a non-idempotent operation occurred. Across three separately collected QNX acquisitions of eight trials each, the interrupted request returned −1 with errno 3 and the service subsequently restarted in both histories. The writer's counter was zero if it stopped before applying the request and one if it stopped afterward. The client initially had the same information in both cases.

Replaying blindly succeeded in the first history and duplicated the effect in the second. Skipping recovery had the opposite failure. CONTINUUM found no observation-based policy using these two actions in the bounded counter model. Giving the decision-maker access to the counter allowed it to retry only if the effect was absent. A second intervention installed a durable receipt before the original request and retried the same operation identifier. That replay succeeded in both histories without a diagnostic read. Every native row includes the old and restarted process IDs, IPC result, receipt status and final application state. [First sealed acquisition](../evidence/challenges/qnx-counter) · [Independent acquisition](../evidence/challenges/qnx-counter-repeat)

## Reproduce the analysis

From the repository root, run:

```sh
python3 -m engine.challenges validate challenges/counter.json
python3 -m engine.challenges analyze challenges/counter.json --bundle evidence/challenges/qnx-counter
python3 -m engine.challenges synthesize challenges/counter.json --bundle evidence/challenges/qnx-counter
python3 -m engine.challenges analyze challenges/counter.json --bundle evidence/challenges/qnx-counter --enable inspect
python3 -m engine.challenges.check challenges/counter.json evidence/challenges/qnx-counter evidence/certificates/counter-diagnosis.json
python3 -m engine.challenges.check challenges/counter.json evidence/challenges/qnx-counter evidence/certificates/counter-receipt.json
```

The baseline analysis returns exit 1 for its FAIL verdict. A passing policy returns 0. Insufficient evidence or a truncated search can return 2 for INCONCLUSIVE. Invalid inputs and rejected certificates return 3. Output is JSON. A fresh certificate can be written using `certify MODEL --bundle BUNDLE --enable inspect --output NEW_FILE`. The command creates a new file. The first acquisition and its repeat have distinct manifest and experiment identities. Each certificate must be checked against the acquisition named inside it.

## State and observation semantics

An underlying state records component versions, persistent fields, an observable label and invariant satisfaction. The explicit initial histories enumerate the possible outcomes of the modeled interruption. The generic planner partitions histories by the observation visible to the recovery decision-maker. The native counter adapter uses actual caller return, errno and restarted status. It never includes the inferred before/after history or hidden counter value in that initial observation. Distinct measured caller observations split the starting belief; incompatible or incomplete measurements cannot certify a decision.

Each reachable belief is a set of underlying states. An action must be available in every member. Every declared environmental outcome contributes a successor. Successors with the same observation stay in the same successor belief. A policy can branch on a visible diagnostic answer. It cannot branch on experimenter-only truth. Passing an individual outcome observation requires its check to be applicable and measured, and a selected policy requires all outcomes of every reachable choice.

The solver expands finitely many beliefs up to the stated budgets. A backward fixed point ranks goal beliefs at zero and admits a higher layer only when an entire action's successors belong to earlier layers. A second pass treats uncertainty optimistically to distinguish insufficient evidence from a known losing policy. Truncation is reported explicitly. A blind-spot witness additionally requires conclusive failure on a shared observation and verified policies when the hidden initial state is revealed. This test accounts for multi-step policies, observation updates and nonterminating choices.

A goal compares declared persistent fields. All reachable policy states must satisfy the modeled invariant. The initial histories represent the already consumed fault for these examples. Additional environmental outcomes can be modeled explicitly as action branches; no unbounded repeated interruption or durable hardware guarantee is implied.

## Intervention results for the counter

| Available capability | Cost | Native result or scope |
|---|---:|---|
| Blind retry and skip | 0 | FAIL under one shared starting observation |
| Inspect the counter | 1 | Verified conditional policy. The before branch retries and the after branch skips |
| Install coupled operation ID receipt | 2 | Verified common replay with one decision for both histories |
| Both catalog options available | 3 | Model admits the receipt policy. Joint installation has no independent native acquisition |

Catalog costs are user-declared units. The engine orders subsets by total cost, subset size and identifier, and searches up to the intervention-set limit. It reports a minimum only when every cheaper candidate has been ruled out. Here it checked all four subsets. The numeric minimum applies to these stated costs and choices. Interventions declare semantics, applicability, preconditions and expected effect. The operator must ensure environmental preconditions; the registered adapter checks observable preconditions such as counter initialization and the durable receipt ID. A composite option that was never exercised jointly is labeled model-validated, even if its chosen individual action has direct evidence.

## Independent verification

The certificate binds the canonical model digest, initial histories and proofs, initial observation partition, goal, invariant, fault assumptions, classification, evidence and manifest identities, binary hashes and enabled interventions. Each node lists its full belief members, their content hashes, a finite rank, its selected action, the observation-to-successor mapping, and the source/outcome/check/line proof for every required outcome.

The [checker](../engine/challenges/checker.py) receives the actual model and original sealed bundle independently. It walks the candidate witness without calling the search routine. It regenerates required successors from every underlying state, recomputes observation partitions, checks evidence applicability and rejects missing branches or unsupported actions. It requires every chosen edge to decrease the rank and all terminal states to satisfy the goal. Unreachable extra claims are rejected. Shared code validates strict model syntax, verifies hash manifests and binds measured facts to the registered protocol. The checker independently evaluates the policy traversal, completeness and progress conditions. Certificate acceptance establishes only these properties relative to the bounded model and evidence. Observation authenticity, physical-system safety, completeness of the fault model and regulatory certification remain outside its scope.

## Bring a different failure

Start with the [plain-language worksheet](../challenges/TEMPLATE.md) or [mailbox challenge](../challenges/mailbox.json). The mailbox fixture models three services, rotating a readable payload into an archive, and rebuilding an index. An old open spool and a sealed archive initially look equally stale; a third starting state already has a current index. Staging a copy is safe in both ambiguous histories. Publishing may encounter either an online or offline index. The latter requires an extra reopen operation before indexing. The generic engine finds a four-choice policy and independently certifies all six reachable belief nodes without an add-on intervention. Its observations are synthetic. [Mailbox fixture](../challenges/fixtures/mailbox) · [Mailbox certificate](../evidence/certificates/mailbox.json)

```sh
python3 -m engine.challenges analyze challenges/mailbox.json --bundle challenges/fixtures/mailbox
python3 -m engine.challenges.check challenges/mailbox.json challenges/fixtures/mailbox evidence/certificates/mailbox.json
```

| Required field | Meaning |
|---|---|
| `format`, `id` | Format 1 and challenge identity |
| `components` | Component names mapped to their explicitly supported versions |
| `states` | Underlying history aliases with versions, persistent string fields, visible observation label and boolean invariant |
| `initial` | Initial possible states mapped to the check witnessing each starting history |
| `goal`, `invariant` | Required terminal persistent values and human-readable invariant declaration |
| `actions` | Allowed intervention prerequisites and per-source lists of all required environment outcomes. Each outcome has a destination and a unique observation check |
| `interventions` | Information or behavior interventions with nonnegative cost, semantics, precondition, effect and applicable states |
| `fault_budget`, `assumptions` | Scope of interruption histories and environmental assumptions |
| `limits` | Maximum explored beliefs, evaluated action choices, and intervention subsets |

The loader rejects undeclared references, duplicate state identities, reused check IDs, missing branches, ambiguous outcome names, unsupported fields, and oversized structures. The model author is responsible for enumerating genuine environmental outcomes and defining truthful invariants. Supplied test fixtures use sealed bundles bound to the exact model digest. An imported challenge can be validated and explored without executing code. A new native workload requires a separately registered and reviewed adapter. The existing release planner continues to use its original scenario and certificate interfaces.

If the initial belief has a single member, an operation may still lead to a blind spot when multiple environmental outcomes share a later observation. For a failed decision the witness search follows confirmed choices from the roots. It returns the first demonstrated conflict, with its observed path and state-specific policies, after checking at most 32 nonsingleton beliefs. An empty witness after this diagnostic limit leaves the blind-spot search incomplete. A returned witness away from the root describes one reachable history.
