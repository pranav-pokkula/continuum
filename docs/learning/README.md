# Read a failed update from the inside out

Start with a question you can answer from the evidence yourself. A process is running again. Has the application recovered? The industrial workload gives you two cases with identical installed binaries and different answers.

## The system behind one temperature reading

QNX Neutrino is a microkernel operating system. Programs run in separate address spaces. For this workload the kernel transfers requests and replies between three processes. The sensor produces a temperature, the configuration service owns a threshold record and the controller requests both. The runner starts each version, checks its identity, asks for a reading, injects an application checkpoint and collects the result. The host orchestrator retains the evidence after the disposable QEMU guest stops. Follow [main.c](../../native/services/main.c), [the runner](../../native/runner/main.c) and [the guest transport](../../scripts/qnx.py).

A channel belongs to a server. A connection lets a client send to that channel. In `exchange`, follow `ConnectAttach`, `TimerTimeout`, `MsgSend` and `ConnectDetach`. The client can be SEND-blocked while waiting for the server to receive the request. After receipt it can be REPLY-blocked until the server replies or an error or timeout releases it. A timeout bounds the wait. The absence of a reply tells you too little to decide whether the server has already modified persistent data. The test inspects the actual record and child exit. [IPC source](../../native/services/ipc.c) · [QNX message sending](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html)

The runner starts a service with `posix_spawn`, receives its channel identifier on an inherited pipe, identifies it by IPC, and reaps a controlled exit with `waitpid`. Relaunching an old executable creates a new process and channel. Persistent files survive that process change. In `write_state`, find the temporary write, flush, fsync and rename. Version 1 stores degrees, while version 2 stores millidegrees. Configuration reads explicitly reject an unsupported schema. A QEMU checkpoint after file publication is an application interruption test. Physical power loss has additional filesystem and hardware behavior. [Lifecycle](../../native/runner/process.c) · [Record operations](../../native/services/state.c)

## Exercise 1 · Locate evidence, then predict an outcome

From the repository root, use a terminal with Python 3. First write down your prediction for restarting configuration v1 when the active record says schema 2. Then inspect four raw events.

```sh
python3 - <<'PY'
import json
from pathlib import Path
rows = [json.loads(line) for line in Path("evidence/samples/qnx-industrial/events.jsonl").read_text().splitlines()]
for n in (20, 21, 36, 37):
    e = rows[n-1]
    print(n, e["check"], e["versions"], e["schema"], e["threshold_mc"], e["observed"])
PY
```

Rows 21 and 37 both have sensor 2, controller 2 and configuration 1. The first yields `schema_unsupported`. The second has schema 1 and yields `ok`. Point to the intervening restore at row 36. The old service can run in both cases. Only the restored branch satisfies the application contract.

## Exercise 2 · Walk the operator and environmental choices

```sh
python3 -m engine plan scenarios/examples/industrial.json --bundle evidence/samples/qnx-industrial
python3 -m engine plan scenarios/examples/industrial.json
```

In the first result, follow controller upgrade, sensor upgrade, configuration upgrade, snapshot and migration. The operator chooses a migration. Its declared outcomes include normal completion and an interrupted write. All required outcomes must lead to a known acceptable continuation. The desired release is one accepted terminal. A named, healthy fallback is also permitted on a fault branch. Attractors are sets of states from which such a terminal can be reached. Growing them one layer at a time gives a decreasing rank for each accepted action. A cycle that can spin forever cannot enter a new layer on that basis. The second command exits 2 with INCONCLUSIVE because required observations are missing. [Planner](../../engine/planner.py) · [Scenario](../../scenarios/examples/industrial.json)

## Exercise 3 · Challenge a claim without trusting the planner

```sh
python3 -m engine.release_certificate verify scenarios/examples/industrial.json evidence/samples/qnx-industrial evidence/certificates/industrial.json
python3 -m unittest tests.unit.test_release_certificate -v
```

The attached industrial certificate contains choices, all declared outcomes, exact state identities, evidence references and progress ranks. The checker follows the supplied policy. It separately verifies the model, bundle and binary bindings and checks each obligation. In the industrial record it visits eight nodes and seven outcomes. The unit test disables the search function while checking a witness, then mutates branches, rank, state identity, action and evidence. A checker that accepts one of those invalid witnesses has a defect. These tests share some parsing and evidence bindings with production. Independence here describes the checking algorithm. It does not establish human independence or completeness of the physical model. [Checker](../../engine/release_certificate.py) · [Mutations](../../tests/unit/test_release_certificate.py)

## Reasoning with missing information

Imagine an increment request. An operator sees “no reply” after a service exits. In history A the counter still reads zero. In history B it already reads one. Retrying satisfies the goal of exactly one effect in A and duplicates it in B. Skipping leaves A incomplete. The two histories are **observation-equivalent** under that limited view. A **belief state** is the set of concrete histories still possible given what the operator knows. An action intended to be safe in that belief must handle every member.

A **diagnostic intervention** permits a trustworthy extra observation before choosing an action. A counter query could partition the belief if it always reports the committed effect and is in budget. Ask what a stale read would do to this argument. A **behavioral intervention** changes the operation. For example, a stable transaction ID and a durable record of completed IDs can make repeating the same logical request idempotent. Correctness depends on atomically associating the ID with its effect. The full-state industrial release graph assumes its declared distinctions are known. Use the counter lab’s own model, evidence and checker for any additional partial-observation claim.

## Benchmark literacy

Read the frozen case manifest before looking at results. Write down a failure case, a healthy case and a case with insufficient evidence. Predict each baseline: final release only, dependency ordering, normal cross-version route, immediate rollback, and modeled recovery. Compare a wrong green answer with a conservative unknown. Record denominators, missing inputs, which branches were actually tested and the model’s fault budget. Twenty authored model cases exercise a different question from forty-four measured checks in one QNX acquisition. An independent implementation can check finite examples. It cannot establish representativeness of the workload. [Evaluation](../../engine/evaluation.py) · [Validation](../VALIDATION.md)

## Written answers for technical questions

| Question | Answer to verify yourself |
|---|---|
| Why can restoring a binary fail? | The old reader may run correctly yet reject persistent data written in a newer format. Compare rows 21 and 37. |
| How can eight failures coexist with PASS? | A rejected action can fail its contract. PASS applies to the selected policy, whose required branches have evidence and acceptable continuations under explicit assumptions. |
| What does a missing reply prove? | The client did not receive its acknowledgment. Look for evidence of the lasting effect before deciding to retry. |
| What can the certificate establish? | Its finite policy satisfies its declared successors, evidence and termination checks. Unmodeled faults, physical timing and deployment assumptions remain outside that statement. |
| How would you use this on another product? | Supply a scenario and contract vocabulary, declare hidden state and allowed actions, and implement a bounded native adapter for the owned workload. Synthetic fixtures exercise only the planner. |
| Who did the work? | The owner directed the scope and supplied the licensed environment. The owner reports the original SDK setup and Hello World, and personally authenticated the target. Codex produced substantial code, tests and documentation and ran the recorded project checks. Describe additional personal exercises only after doing them. |

Keep a learning log with the date, command, your prediction, observed result, evidence line and what changed in your understanding. For an email answer, start with the observed failure, cite one line of evidence, explain the model limit and say exactly what you personally verified. [Authorship record](../../AI_ASSISTANCE.md)

The [counter exercise](counter.md) walks through the measured QNX ambiguity, the two retested interventions, the host mutation survivors and an email-length technical explanation.
