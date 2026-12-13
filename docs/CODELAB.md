# When Rollback Isn't Enough

## Building and Testing Recoverable Software Updates on QNX 8.0

Three processes share a simple requirement. The sensor reports 42 °C, the configuration service supplies a 45 °C threshold, and the controller must understand both values. During a migration the threshold record changes from whole degrees to millidegrees. Rolling back the executable can leave the new record behind.

You will compile two versions of each service, trace a synchronous QNX request, interrupt a migration inside the process that owns the data, and test a recovery procedure. The native experiment runs independently of the web application.

### 1. Check your tools

Use a licensed QNX SDP 8.0 installation, a QNX 8 x86-64 target you may test, a POSIX shell, a C11 compiler for the host exercise, Python 3, SSH, GNU make and enough guest storage for seven small executables. On Apple Silicon the supplied adapter uses an existing Linux build container inside Colima and an existing QEMU image in snapshot mode. Use your authorized installation to supply the SDK and target.

From the repository root, run the following commands.

```sh
native/tests/host-state.sh
python3 -m engine scenario validate scenarios/examples/industrial.json
```

The first command compiles the production state reader, migration and recovery functions using your host compiler and runs them in a fresh temporary directory. This line was observed on the development host.

```text
PASS host persistence, schema validation and checkpoint regression
```

The second command validates the industrial release graph. Note the scenario hash so you can compare it with the metadata of your eventual native run.

### 2. Follow the message through the system

```text
                         HEALTH
runner  ───────────────────────────► controller
  │                                      │
  │ start, replace, identify             ├── SAMPLE ────► sensor
  │                                      │                  └─ value + encoding
  │                                      └── THRESHOLD ─► config
  └── MIGRATE / SNAPSHOT / RESTORE ──────────────────────►  └─ threshold.record
```

Each service creates a QNX channel and writes its channel ID to a private readiness pipe. The runner supplies the PID and channel IDs of the current dependencies to the controller. Examine `exchange` in `native/services/ipc.c`. It attaches a side channel, sets a timeout covering the SEND and REPLY states, calls MsgSend, and detaches the connection. The receiving service calls MsgReceive, validates the envelope, and replies through the returned receive ID. [QNX message sending](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html)

Trace the two versions in `native/services/workload.c`. Controller v1 advertises encoding 1. Controller v2 advertises encodings 1 and 2. Sensor v1 sends the integer 42 in whole degrees. Sensor v2 sends 42000 in millidegrees. A v1 controller paired with a v2 sensor gets `wire_unsupported`. A compatible controller checks that the converted sample equals 42000 m°C. Identify the change in the consumer that lets you upgrade the sensor safely.

### 3. Build the independent services

With an initialized licensed Linux SDK shell, execute the following command from the repository root.

```sh
make -C native -j1 QNX_VARIANT=gcc_ntox86_64
```

On the established Apple Silicon environment, use the project adapter for the equivalent build. Adapt the public configuration example to your existing mounts and image location first. Store machine-local settings in `.continuum/config.json`.

```sh
python3 scripts/qnx.py start-build
python3 scripts/qnx.py build
python3 scripts/qnx.py stop-build
```

The build emits `sensor-v1`, `sensor-v2`, `controller-v1`, `controller-v2`, `config-v1`, `config-v2` and `continuum-runner` in `build/native/`. The adapter also stamps source and executable hashes in `build/native/build.json`. It needs this stamp for deployment. Each service receives its role and version at compile time. Inspect the pattern rules in `native/Makefile`.

### 4. Capture the migration at the failure boundary

Open `native/services/state.c`. The old reader recognizes the canonical bytes `CTR1 C 45\n`. The new reader recognizes these bytes and `CTR2 mC 45000\n`. The schema gate rejects a newer record when the configured reader version is too old. Examine how the code validates the entire record, including its length and units.

In the AFTER_COMMIT operation, config v2 writes and flushes the new state to a staging file, renames it over the active record, then calls `_exit(CHECKPOINT_EXIT)`. It exits before returning to the service loop that calls MsgReply. The parent must observe the failed exchange, the child's exact exit status and schema 2 on disk. The checkpoint tests a specific process failure on a running filesystem.

On the established environment, start the authorized target if it is stopped. For a target you already started, continue with `wait`. If SSH needs first-use verification or authentication, follow the console fingerprint procedure in the reproduction guide.

```sh
python3 scripts/qnx.py start-target
python3 scripts/qnx.py wait
python3 scripts/qnx.py probe
python3 -m engine experiment run scenarios/examples/industrial.json --output .continuum/runs/codelab-01
```

The last command creates a new host evidence directory. Choose an unused directory name for each reproduction. Deployment reads back every executable over authenticated SSH. The supervisor starts fresh processes and resets the persistent record and snapshot for each branch. [Environment and authentication](REPRODUCTION.md)

### 5. Diagnose the rollback

Inspect the recorded events for the two interruption branches.

```sh
python3 - <<'PY'
import json
from pathlib import Path
path = Path(".continuum/runs/codelab-01/events.jsonl")
for line in path.read_text().splitlines():
    row = json.loads(line)
    if row["branch"] in {"exposed_interruption", "protected_interruption"}:
        print(row["check"], row["verdict"], row["observed"], row["schema"])
PY
```

Expected sequence for the exposed branch follows. These lines are expected test behavior. Use the retrieved JSONL and the evidence index for observed target results.

```text
migrate.interrupt PASS config_exited_after_commit_before_reply 2
rollback.exposed FAIL schema_unsupported 2
```

At failure the versions are sensor 2, controller 2 and config 1. Earlier in this run those same executables processed a schema 1 threshold successfully. Compare the `sensor.upgrade` and `rollback.exposed` observations. Find the record field that distinguishes the two states. A PASS on the interruption check confirms that the checkpoint occurred. The release health contract then fails when the old config reader opens the record.

### 6. Implement the recovery rule

In `config_operation`, follow the SNAPSHOT case. It captures a validated schema 1 record before migration. RESTORE reads that snapshot, validates it with the selected reader and rewrites the active record. The runner then retires the snapshot and repeats the controller's health probe through both services. The safe terminal condition requires a schema 1 threshold of 45000 m°C plus a working sample at 42000 m°C.

```text
protected_migrate.interrupt PASS config_exited_after_commit_before_reply 2
rollback.protected_before_restore FAIL schema_unsupported 2
restore.protected PASS legacy_record_restored 1
restored.health PASS ok 1
```

These are expected protected-branch observations. Independently check the complete retrieved stream, verify its manifest, and inspect the conditional policy.

```sh
python3 native/tests/verify_run.py .continuum/runs/codelab-01/events.jsonl
python3 -m engine evidence verify .continuum/runs/codelab-01
python3 -m engine plan scenarios/examples/industrial.json --bundle .continuum/runs/codelab-01
```

The scenario admits rollback and approved snapshot restoration after one post-commit interruption. A healthy 221 release carrying the original threshold is an approved recovery terminal. The normal path must reach 222 with schema 2. Deleting the evidence bundle from the planner command yields an inconclusive assessment. A fresh native execution requires another experiment run.

### 7. Try a different failure

- Inspect `migration.before_publish` and `migration.restart`. A candidate has been written when the service exits. Which version of the active record is visible to config v1?
- In a disposable copy, change the old threshold to 46 °C in the host state exercise. Update only the initial write and run the exercise. Locate the failing readback assertion and explain which recovery invariant it checks.
- In `native/services/ipc.c` locate both timeout flags. In the withheld-reply experiment, which blocking state does the client enter once the server receives its request? Compare your prediction with `timeout.bounded`. [QNX TimerTimeout](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timertimeout.html)
- To repeat a single branch on a manually provisioned guest, copy the seven original target binaries into a fresh writable directory you own. From that directory run `./continuum-runner exposed` or `./continuum-runner protected`. Its stdout is JSONL. The full adapter adds deployment hashes, target metadata and an integrity manifest.

### 8. Clean up and troubleshoot

The runner reaps only its own child processes. It removes the files it created in its private experiment directory. The adapter retrieves evidence before removing its temporary deployment. Keep the host evidence bundle for inspection. Stop a project-owned snapshot guest after retrieval.

```sh
python3 scripts/qnx.py stop-target
```

- **No trusted host key or authentication failed.** Verify the fingerprint from the project-owned serial console and authenticate interactively using the documented helper. Credentials stay with the authorized operator. The current execution status lives in the evidence index.
- **Channel creation failed.** Check the service's stderr and the guest's configured permission to create public local channels. Bring the exact error to your target administrator.
- **Source or artifact changed.** Rebuild through the adapter and select a fresh evidence directory.
- **Missing event or incomplete run.** Inspect `error.txt`, `runner.stderr`, `runner.stdout` and `metadata.json` when present. Missing observations leave the relevant contracts unknown.
- **Migration changed after a reboot.** QEMU snapshot mode can discard guest files. The host bundle retains the measured record identities and observations.

Original source and tutorial are part of CONTINUUM. The SDK, operating system and target image are supplied separately under QNX terms. See the repository license and attribution record before redistribution. This standalone tutorial follows the official collection's hands-on, step-oriented format. [QNX codelab conventions](https://github.com/qnx/codelabs)

[Evidence index](../EVIDENCE_INDEX.md) · [QNX API map](QNX_TECHNOLOGIES.md) · [Project license](../LICENSE)

## Compare with the recorded QNX result

Both complete runs on QNX 8.0.0 x86-64 produced these functional outcomes. Start with the verified recording or run the commands above on your authorized target.

| JSONL line | Check | Observed result |
|---|---|---|
| 21 | rollback.exposed | FAIL, schema_unsupported, config v1 with schema 2 |
| 36 | restore.protected | PASS, legacy_record_restored, schema 1 |
| 37 | restored.health | PASS, ok, sensor 2 / controller 2 / config 1, received 42000 millidegrees |

```sh
python3 native/tests/verify_run.py evidence/samples/qnx-industrial/events.jsonl
python3 scripts/compare_runs.py evidence/samples/qnx-industrial evidence/reproduction/qnx-industrial
```

The clean-checkout execution reused the verified native binaries and owner's authenticated snapshot. [Acquisition manifest](../evidence/samples/qnx-industrial/manifest.json)

## Follow the lost reply

Use two independently acquired QNX traces to predict a duplicate effect, inspect a missing effect, and compare a diagnostic read with receipt-based recovery. [The lost reply](codelab/counter.html)

## Developer adoption edition

Five allowlisted v1 Recovery Contracts drive recorded verification or serialized acquisition. Git conflict recovery and industrial schema pairing each have a native acquisition and a checked policy. The original release and belief planners retain their separate semantics. [Contract, commands and trust boundary](RECOVERY_CONTRACT.md) · [Industrial experiment and differential results](UNIFIED_EXPERIMENT.md)
