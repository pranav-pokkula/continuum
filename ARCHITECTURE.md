# Architecture and execution model

```mermaid
flowchart TD
  scenario[Versioned scenario] --> engine[Bounded AND-OR planner]
  compiler[Licensed QNX qcc] --> binaries[Six service binaries and runner]
  binaries --> ssh[Loopback SSH • verified artifact readback]
  ssh --> runner[QNX runner • isolated working directory]
  runner --> controller[Controller process]
  controller -->|MsgSend SAMPLE| sensor[Sensor process]
  controller -->|MsgSend THRESHOLD| config[Configuration process]
  config --> record[Application record and optional snapshot]
  runner --> events[JSONL observations]
  events --> receipt[SHA-256 bundle + scenario and binary identities]
  receipt --> engine
  engine --> report[Decision, normal sequence and conditional recovery]
  report --> cli[Offline CLI]
  report --> ui[Local workstation and static export]
```

## What the controller checks

The sensor represents 42 degrees Celsius as 42 in protocol v1 and 42000 in v2. The v2 controller understands both and converts to canonical millidegrees. Each independent configuration process reads the current record. The workload invariant uses a 45000 millidegree threshold. Wire compatibility, semantic correctness and ability to read the persisted record have separate observable failure modes.

The native runner starts the versioned processes, records identities, subscribes to their private readiness pipes and exercises QNX channels. The configuration service can exit at a specific point after persisting a change and before replying. The runner verifies the observed exit and record, attempts rollback and checks health again. A separate branch saves and restores a compatible record. The host POSIX integration test uses the same runner, persistence functions and controller behavior with Unix-domain request/reply transport.

## Why a successful upgrade can be rejected

Upgrade-controller, upgrade-sensor and upgrade-config can lead to a working new release. Direct migration changes the record. If the writer disappears after publishing it, reverting the config binary leaves the old reader with a schema it cannot interpret. A snapshot taken before migration makes a different recovery action possible. Thus a state tracks service versions, process availability, communication, record identity, recovery capabilities, workload, contracts, history and remaining fault budget.

The engine computes a finite winning region. An engineer can choose among actions. For a chosen action, all required outcomes must reach an accepted state through evidence-supported steps. A decreasing rank prevents an indefinite retry from certifying recovery. The normal branch leads to the desired release; the industrial interruption branch may terminate at an approved 2/2/1 release with the original threshold and working communication. Required observations that are missing or outside the exploration budget leave the decision inconclusive.

## Trust and persistence

A bundle contains structured events, the scenario digest, observed environment, artifact identities and a hash manifest. Each verdict names its evidence class. SQLite stores local workstation history. Recorded replay reopens existing observations. Reproduction starts new processes and creates a new run ID. Released evidence contains no guest image or proprietary toolchain. The finite model makes no claim about undeclared faults, repeated interruptions outside its budget or physical storage durability.

Implementation details and exact supported fields are in [Scenario authoring](docs/SCENARIOS.md), [Local target transport](docs/TRANSPORT.md) and [QNX technology mapping](docs/QNX_TECHNOLOGIES.md).

## Recovery with partial observations

```mermaid
flowchart LR
    C[Client MsgSend] --> W[QNX writer]
    W --> R[Counter and operation receipt]
    W --> X[Controlled process exit]
    X --> H[Restart and reconnect]
    H --> E[Sealed native observations]
    M[Challenge and intervention catalog] --> P[Belief and policy search]
    E --> P
    P --> K[Recovery certificate]
    K --> V[Independent verifier]
    M --> V
    E --> V
    V --> U[CLI and workstation]
```

The caller sees the IPC result and service restart. Only the experiment harness can read the interruption boundary. The diagnostic action supplies one explicit observation. Receipt-bearing replay changes the writer before the interrupted request. The adapter checks the protocol, binary identity, raw trial semantics, operation ID and terminal count when binding measurements to the registered counter model. Challenge files describe finite outcomes and contain no executable hooks. [Native implementation](native/ambiguity) · [Model and verifier](engine/challenges) · [New workload guide](docs/CHALLENGES.md)

## Release Passport and evidence adapters

The CLI and workstation both call `engine.passport.build_passport`. A release definition goes through the complete-state planner and release certificate checker. A failure challenge goes through belief exploration, catalog search and the separate challenge certificate checker. A native challenge adapter matches a registered model and interprets measured application fields. SQLite reports distinguishable transaction outcomes. The counter reports observationally identical failures. Both use the generic challenge solver.

The JSON export binds inputs and checker outputs under a schema version and content digest. HTML is a script-free rendering of the same decision. The FastAPI and read-only exports offer a fixed case catalog. The CI workflow operates on the checked-in industrial bundle and compares local build-input hashes to the acquisition receipt. [Release Passport](docs/PASSPORT.md)

## Developer adoption edition

Five allowlisted v1 Recovery Contracts drive recorded verification or serialized acquisition. Git conflict recovery and industrial schema pairing each have a native acquisition and a checked policy. The original release and belief planners retain their separate semantics. [Contract, commands and trust boundary](docs/RECOVERY_CONTRACT.md) · [Industrial experiment and differential results](docs/UNIFIED_EXPERIMENT.md)
