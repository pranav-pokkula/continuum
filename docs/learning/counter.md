# Recovering when the client cannot tell what happened

The counter workload gives us an actual QNX case where knowing the client error is insufficient. Both observable outcomes return -1, errno 3 and a restarted service. The controlled test knows which checkpoint ran. Production recovery would have to decide using its permitted observations. [Counter event stream](../../evidence/challenges/qnx-counter/events.jsonl)

## A five-minute exercise

First predict the four numbers in a two-by-two table. Put retry and skip on the rows; put interrupted before effect and interrupted after effect on the columns. Start at zero, attempt a single increment, and require a final count of one. Then compare your table to the measured rows:

```sh
python3 - <<'PY'
from pathlib import Path
import json
events = [json.loads(x) for x in Path("evidence/challenges/qnx-counter/events.jsonl").read_text().splitlines()]
for row in events:
    print(row["boundary"], row["action"], "client errno", row["client_errno"],
          "diagnostic", row["diagnostic"], "final", row["final_count"], row["verdict"])
PY
```

| Choice | Before | After | What it uses |
|---|---:|---:|---|
| Retry | 1 | 2 | Shared caller observation |
| Skip | 0 | 1 | Shared caller observation |
| Inspect, then decide | 1 | 1 | Reconnected service reads count 0 or 1 |
| Replay with receipt support | 1 | 1 | Persistent operation ID associated with the original effect |

The runner reads the hidden count to check the experiment. The basic retry and skip paths do not get to use that oracle. Inspect earns additional information through an actual IPC request. Receipt replay changes the write protocol. It must exist when the original request runs. Find the two `_exit` sites around `apply_increment`, the stable operation ID, and the duplicate check. [Counter service](../../native/ambiguity/counter.c) · [Durable record](../../native/ambiguity/record.c)

## Decision exercise

Draw one circle containing BEFORE and AFTER. This is a belief state. Draw one outgoing arrow for retry and one for skip. An action is available only if every possible concrete state can take it and meet the obligation. Cross out each unsuccessful arrow. Now enable inspection. Its two observable results split the circle; each smaller circle can choose a different next action. A receipt intervention instead changes the possible effect of replay and leaves the hidden history unresolved. Costs 1 and 2 in the scenario are declared modeling units, not measured time or money. [Challenge schema instance](../../challenges/counter.json)

A formal claim must name its model, observations, allowed actions and progress condition. Blindly choosing retry for BEFORE and skip for AFTER would rely on hidden information. A certificate checker must reject such a clairvoyant policy even when each of its individual concrete paths reaches the goal. Correctness here means a finite policy under one fault and a bounded intervention budget. Stateful recovery across concurrent writers, intervening increments or another failure would require a different challenge and evidence.

## Check the intervention certificate

```sh
python3 -m engine.challenges synthesize challenges/counter.json --bundle evidence/challenges/qnx-counter
python3 -m engine.challenges.check challenges/counter.json evidence/challenges/qnx-counter evidence/certificates/counter-diagnosis.json
```

The synthesis output ranks the declared interventions. Read the cost and validation class together. The separate verifier follows the observation partition and checks each enabled action, contract reference, evidence digest and decreasing rank. It must accept the supplied diagnosis witness and reject a copy with a required observation branch removed. A different workload, the three-stage mailbox, has its own fixture-based certificate. Retain its synthetic evidence label whenever comparing results.

## What mutation scores actually say

Open the stored report. The record harness compiled each modified C source in isolation on the host. The first pass caught five of seven mutants. Strengthening the malformed-record regression caught the trailing-byte mutant. The final pass caught six of seven; omitting fsync survived. A surviving mutant identifies a test limitation. In particular, observing a file immediately after a successful write on a running machine does not test power-loss durability. [First pass](../../native/ambiguity/tests/mutation-results.json) · [Final pass](../../native/ambiguity/tests/mutation-final.json) · [Mutation runner](../../native/ambiguity/tests/mutate.py)

```sh
python3 native/ambiguity/tests/mutate.py
```

Use a C11 host compiler for this exercise. Record which mutants survived and propose a new test for one of them. Treat the result as host-side mutation testing. The native target evidence remains the QNX acquisition.

## Written explanation

“After the server restarted, the client had the same IPC error whether the durable effect was absent or present. I checked the two native rows. Retrying duplicated the effect in one history and skipping lost it in the other. Allowing a diagnostic read made a conditional policy possible. A preinstalled durable receipt gave us another tested repair under the single-writer, one-interruption model.”

Use “I checked” only after you have personally completed the replay. An owner learning log can record your prediction and the row that changed it.
