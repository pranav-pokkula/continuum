#!/usr/bin/env python3
"""Independently check the observations in a complete QNX runner 'all' stream."""
import argparse
import json
from pathlib import Path


def require(value, message):
    if not value:
        raise ValueError(message)


def verify(rows):
    require(rows and [r["seq"] for r in rows] == list(range(1, len(rows) + 1)),
            "sequence numbers must start at 1 and be contiguous")
    index = {(r["branch"], r["check"]): r for r in rows}
    require(len(index) == len(rows), "duplicate check within one branch")

    def check(branch, name, verdict, observed, schema=None):
        row = index[branch, name]
        require((row["verdict"], row["observed"]) == (verdict, observed), f"{branch}/{name}: unexpected outcome")
        if schema is not None:
            require(row["state_read"] == "ok" and row["schema"] == schema and row["threshold_mc"] == 45000,
                    f"{branch}/{name}: incorrect record")
        pids = [row["pids"][role] for role in ("sensor", "controller", "config")]
        active = [pid for pid in pids if pid > 0]
        require(len(active) == len(set(active)) and min(pids) >= 0, f"{branch}/{name}: invalid process identities")
        if row["verdict"] == "PASS" and row["observed"] == "ok":
            require(len(active) == 3 and row["received_mc"] == 42000 and
                    row["wire_encoding"] == row["versions"]["sensor"], f"{branch}/{name}: incomplete IPC evidence")
        return row

    for s in (1, 2):
        for c in (1, 2):
            for k in (1, 2):
                bad = s == 2 and c == 1
                row = check("legacy_record_matrix", f"matrix.{s}{c}{k}", "FAIL" if bad else "PASS",
                            "wire_unsupported" if bad else "ok", 1)
                require(row["versions"] == dict(sensor=s, controller=c, config=k), "wrong matrix version")
    check("legacy_record_matrix", "sensor.early_upgrade", "FAIL", "wire_unsupported", 1)

    for branch in ("direct_normal", "exposed_interruption", "protected_normal", "protected_interruption"):
        versions = [(1, 1, 1), (1, 2, 1), (2, 2, 1), (2, 2, 2)]
        keys = ("initial.health", "controller.upgrade", "sensor.upgrade", "config.upgrade")
        for key, (s, c, k) in zip(keys, versions):
            row = check(branch, key, "PASS", "ok", 1)
            require(row["versions"] == dict(sensor=s, controller=c, config=k), f"{branch}/{key}: wrong version")
        if branch.startswith("protected"):
            row = check(branch, "config.snapshot", "PASS", "legacy_snapshot_readback", 1)
            require(row["snapshot_read"] == "ok" and row["snapshot_schema"] == 1 and
                    row["snapshot_threshold_mc"] == 45000, "missing restorable state")
        if branch.endswith("normal"):
            migrate = "protected_migrate.normal" if branch.startswith("protected") else "migrate.normal"
            check(branch, migrate, "PASS", "committed_state_readback", 2)
            row = check(branch, "desired.health", "PASS", "ok", 2)
            require(row["snapshot_read"] == "snapshot_missing", "completed normal branch retained snapshot")
        else:
            protected = branch.startswith("protected")
            key = "protected_migrate.interrupt" if protected else "migrate.interrupt"
            row = check(branch, key, "PASS", "config_exited_after_commit_before_reply", 2)
            require(row["pids"]["config"] == 0, "config was still active")
            failure = "rollback.protected_before_restore" if protected else "rollback.exposed"
            row = check(branch, failure, "FAIL", "schema_unsupported", 2)
            require(row["versions"]["config"] == 1 and row["pids"]["config"] > 0,
                    "failed rollback must run the older config binary")
            if protected:
                check(branch, "restore.protected", "PASS", "legacy_record_restored", 1)
                row = check(branch, "restored.health", "PASS", "ok", 1)
                require(row["versions"] == dict(sensor=2, controller=2, config=1) and
                        row["snapshot_read"] == "snapshot_missing", "incorrect recovered release")
    check("controlled_diagnostics", "timeout.bounded", "PASS", "reply_timed_out", 1)
    check("controlled_diagnostics", "timeout.reconnect", "PASS", "ok", 1)
    check("controlled_diagnostics", "migration.before_publish", "PASS", "unpublished_candidate_readback", 1)
    check("controlled_diagnostics", "migration.restart", "PASS", "ok", 1)
    check("controlled_diagnostics", "record.invalid", "FAIL", "invalid_application_record")
    check("controlled_diagnostics", "restore.missing", "FAIL", "snapshot_missing")
    check("controlled_diagnostics", "threshold.semantic", "FAIL", "semantic_mismatch")
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    path = parser.parse_args().events
    try:
        count = verify([json.loads(line) for line in path.read_text().splitlines()])
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"integration evidence check failed: {error}\n")
    print(f"PASS industrial integration observations ({count} events)")
