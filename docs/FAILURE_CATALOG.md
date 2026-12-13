# Failure catalog

A failed product contract and a failed experiment run have different consequences. The runner can reproduce an expected incompatibility and complete successfully. A broken transport or incomplete transfer produces an inconclusive experiment. The event key identifies the observation to inspect in a complete industrial bundle. Use the [evidence index](../EVIDENCE_INDEX.md) to determine which execution environment actually produced any given record.

| Check or test | Condition | Observation and policy consequence |
|---|---|---|
| `sensor.early_upgrade`, `matrix.211`, `matrix.212` | New sensor offers a representation the old controller cannot consume | Health returns `wire_unsupported`. Upgrading the controller first admits both wire versions |
| `migrate.interrupt` | Config commits schema 2 and exits before its reply | Installed versions remain 222. The config PID is absent and schema 2 persists. An outage requires a continuation |
| `rollback.exposed` | Roll back to config 1 after the schema 2 commit | Older service runs and returns `schema_unsupported`. Direct migration has an unacceptable required branch under the declared recovery operations |
| `protected_migrate.interrupt`, `restore.protected`, `restored.health` | Same post-commit outage with a verified old-format snapshot | Restoring schema 1 and running config 1 preserves the threshold. Recovered release 221 requires its own health check |
| `rollback.protected_before_restore` | Attempt to read the committed state before applying the snapshot | Rollback to the older binary still reports `schema_unsupported`. Keeping an unconsumed snapshot alone does not recover service |
| `migration.before_publish`, `migration.restart` | Candidate schema 2 written while active schema 1 remains published | Restart can still use the old record. The active file and candidate are checked separately |
| `record.invalid`, `threshold.semantic` | Malformed application record or syntactically valid drifted alarm threshold | Health reports a parse or semantic contract violation. This exercises application data validation |
| `restore.missing` | Attempt recovery without a saved snapshot | The application reports `snapshot_missing`. This operation cannot supply an accepted recovery |
| `timeout.bounded`, `timeout.reconnect` | Project service withholds a reply | Caller must regain control, then reconnect and complete an independent health probe. QNX-specific timeout behavior requires a QNX execution record |
| Relay synthetic `reader.retry` | Acknowledgment disappears with an envelope still buffered | A verified deduplication journal allows retry. An unavailable journal observation leaves the policy inconclusive |
| Unit and evaluation cases | Missing evidence, wrong branch context, incomplete run, exploration cutoff or unproductive retry cycle | Unknown evidence and cutoff preserve uncertainty. A finite graph with no progress path remains losing even if the cycle steps succeed |

To inspect the fixture counterexample, run:

```sh
python3 -m engine report scenarios/examples/industrial.json --bundle scenarios/fixtures/industrial --json
```

The direct route walks through `controller.upgrade`, `sensor.upgrade`, `config.upgrade`, `migrate.interrupt` and `rollback.exposed`. In the sealed Darwin host sample, those five checks appear consecutively on the exposed-interruption branch at JSONL lines 17–21. The report links each line in order. Compare the check keys and references with the protected route's snapshot, interruption, restoration and terminal probe. For actual reproduction use the execution commands in [scenario documentation](SCENARIOS.md) and use its fresh bundle. No trace has been certified globally minimal.

The native QNX run and its independent repeat now show the same exposed branch at lines 17–21. A working record was restored on the protected branch at lines 36–37. QNX also recorded a reply timeout, a successful new connection, a prepublication exit with an uncommitted candidate, invalid application data, an unavailable snapshot, and a semantically wrong threshold. [Native JSONL](../evidence/samples/qnx-industrial/events.jsonl)
