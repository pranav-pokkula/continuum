# Reproducing a release decision

Start in the repository root. Python 3.9+ is sufficient for the offline planner. The host process rehearsal additionally needs a POSIX host, a C11 compiler, Unix sockets and permission to start child processes. The observations below came from macOS on Apple Silicon. Ordinary Linux CI can run the offline checks without QNX.

## 1. Inspect a sealed run

```sh
python3 -m engine scenario validate scenarios/examples/industrial.json
python3 -m engine evidence verify evidence/samples/host-industrial
python3 native/tests/verify_run.py evidence/samples/host-industrial/events.jsonl
python3 -m engine plan scenarios/examples/industrial.json --bundle evidence/samples/host-industrial
python3 -m engine replay evidence/samples/host-industrial
```

The recorded host run returns a protected normal sequence and an interruption branch that restores the approved legacy record. Inspect the raw rows named `rollback.exposed`, `rollback.protected_before_restore` and `restored.health`. To see what a release verdict looks like without evidence, omit `--bundle`. The CLI then returns INCONCLUSIVE and exit 2.

For the recorded QNX result, use `evidence/samples/qnx-industrial` in the same commands. To compare the independent native runs:

```sh
python3 scripts/compare_runs.py evidence/samples/qnx-industrial evidence/reproduction/qnx-industrial
```

## 2. Re-execute the application on the host

```sh
python3 scripts/host_rehearsal.py --output .continuum/fresh-host-run
python3 -m engine plan scenarios/examples/industrial.json --bundle .continuum/fresh-host-run
python3 -m unittest discover -s tests
sh native/tests/host-state.sh
python3 -m engine evaluate --json
```

Choose a new output directory each time. The rehearsal compiles seven local binaries into a temporary directory and runs the application's real file operations and controlled process exits. The test transport uses private Unix sockets. Compare outcomes, schemas, values and versions across runs. Process IDs, run IDs and hashes can change.

## 3. Build and run the QNX workload

Use an authorized installation of QNX SDP 8.0, the qcc x86-64 toolchain, the existing 8.0 x86-64 QEMU image and the configured loopback SSH account. On Apple Silicon, the original environment uses a Linux build container and Rosetta inside the ARM64 Colima profile. The example config documents the mount, container, SDK and image settings. An existing Linux development host with a licensed SDK can use the native Makefile directly after sourcing its SDK environment. The automated restoration and evidence recipe below targets the existing macOS environment.

```sh
python3 scripts/qnx.py doctor --json
# If the example defaults differ, copy scripts/config.example.json to
# .continuum/config.json and edit the local copy.
python3 scripts/qnx.py start-build
python3 scripts/qnx.py build
python3 scripts/qnx.py stop-build
python3 scripts/qnx.py start-target
python3 scripts/qnx.py wait
```

If the snapshot is already booted, reuse it. On a fresh snapshot the system can generate a new host key. If strict SSH reports a mismatch, run `python3 scripts/authenticate.py` in the owner's local terminal, authenticate on the private serial console and compare the public fingerprint. After the authenticated SSH connection is available, run the application twice.

```sh
python3 scripts/qnx.py probe
python3 -m engine experiment run scenarios/examples/industrial.json --output .continuum/qnx-a
python3 -m engine evidence verify .continuum/qnx-a
python3 native/tests/verify_run.py .continuum/qnx-a/events.jsonl
python3 -m engine report scenarios/examples/industrial.json --bundle .continuum/qnx-a
python3 -m engine experiment run scenarios/examples/industrial.json --output .continuum/qnx-b
python3 native/tests/verify_run.py .continuum/qnx-b/events.jsonl
python3 scripts/qnx.py stop-target
```

The host retains the raw acquisition before shutdown. A timeout, authentication problem or failed upload yields incomplete evidence. Keep error artifacts local; they can contain machine-specific diagnostics. Only reviewed functional evidence goes into a public sample. The clean host and target verification status is recorded in [Validation](VALIDATION.md).

## 4. Add another workload

Copy the declarative relay example, change its service catalog and graph, and validate the file before attaching evidence. The supplied relay bundle is synthetic. Each evidence bundle is bound to a scenario digest. A changed definition needs corresponding observations, and native execution requires a registered adapter. [Scenario format and example](SCENARIOS.md)

## Counter experiment

For an already authenticated QNX 8 x86-64 target and a matching counter build, run `python3 scripts/ambiguity.py run --output .continuum/counter-fresh`. It checks the target, local sources, binary receipt and deployed bytes before running. Compare with `python3 scripts/ambiguity.py compare evidence/challenges/qnx-counter .continuum/counter-fresh`. For offline replay and independent verification, start with the [counter codelab](codelab/counter.html). The two native workloads use separate build receipts and the same guest operation lock.

## Final recorded release and optional SQLite run

Run `python3 -m engine.passport --require-native` for the complete recorded industrial gate. See the [Release Passport](PASSPORT.md) for exit codes and negative cases. The additional [SQLite catalog adapter](../native/sqlite_catalog/README.md) reuses the authenticated guest and its preinstalled executable. Replay of the recorded SQLite observations and certificate requires only Python. Acquire fresh native data one workload at a time.

## Developer adoption edition

Five allowlisted v1 Recovery Contracts drive recorded verification or serialized acquisition. Git conflict recovery and industrial schema pairing each have a native acquisition and a checked policy. The original release and belief planners retain their separate semantics. [Contract, commands and trust boundary](RECOVERY_CONTRACT.md) · [Industrial experiment and differential results](UNIFIED_EXPERIMENT.md)


## Rehearse with real host processes

`python3 scripts/host_rehearsal.py --output build/new-host-run` needs a C11 compiler, Python and a Unix host. It builds in a temporary directory, runs the versioned services through Unix sockets and seals 44 observations after verifying cleanup. This is host execution. To act on QNX, use the licensed toolchain and disposable guest described above.

The original build receipt is [qnx-x86_64.json](../evidence/build/qnx-x86_64.json). The [completed API capture](../evidence/api/completed) and [cancelled capture](../evidence/api/cancelled) retain the native job lifecycle results.
