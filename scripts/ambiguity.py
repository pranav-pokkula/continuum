#!/usr/bin/env python3
"""Build, acquire and independently inspect the bounded counter experiment."""
import argparse
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import uuid

import qnx
from engine.evidence import read_bundle, seal_bundle
from engine.scenario import digest, parse_json

SOURCE = qnx.ROOT / "native/ambiguity"
OUT = qnx.ROOT / "build/ambiguity"
BINARY = "counter-lab"
PROTOCOL = parse_json((SOURCE / "protocol.json").read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def inputs():
    return {p.name: qnx.sha(p) for p in sorted(SOURCE.iterdir())
            if p.name == "Makefile" or p.suffix in {".h", ".c", ".json"}}


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    command = ('source "$1/qnxsdp-env.sh" >/dev/null; cd "$2"; '
               'qcc -V 2>&1 | tee build/ambiguity/qcc.txt; make -B -C native/ambiguity -j1')
    qnx.docker("exec", qnx.CFG["container"], "bash", "-ec", command,
               "build", qnx.CFG["sdk"], qnx.CFG["workspace"])
    compiler = re.search(r"([\d.]+),gcc_ntox86_64\b", (OUT / "qcc.txt").read_text())
    if not compiler:
        raise ValueError("missing x86-64 compiler identity")
    write(OUT / "build.json", {"command": "make -B -C native/ambiguity -j1",
          "compiler": "QNX qcc GCC " + compiler[1] + " gcc_ntox86_64",
          "source_sha256": inputs(), "binary_sha256": {BINARY: qnx.sha(OUT / BINARY)}})


def measure(events):
    wanted = {(h, a) for h in PROTOCOL["boundaries"] for a in PROTOCOL["actions"]}
    observations = {}
    for e in events:
        h, a = e.get("boundary"), e.get("action")
        if (h, a) not in wanted or e.get("check") != f"{h}.{a}":
            raise ValueError("unexpected, duplicate or unbound experiment row")
        wanted.remove((h, a))
        if any(type(e.get(k)) is not int for k in
               ("client_errno", "initial_count", "hidden_count", "final_count", "op_id")):
            raise ValueError("expected integral native measurements")
        if (e.get("client_rc") != -1 or e.get("acknowledged") is not False
                or e.get("exit_status") != 75 or any(type(e.get(k)) is not int or e[k] <= 0 for k in ("old_pid","new_pid"))
                or e["old_pid"] == e["new_pid"] or e["client_errno"] <= 0 or e.get("restarted") is not True
                or e["initial_count"] != 0 or e["hidden_count"] != int(h == "after")
                or e["op_id"] != 4107 or e.get("receipt_enabled") is not (a == "receipt")):
            raise ValueError("interruption or intervention preconditions differ")
        if e.get("verdict") != ("PASS" if e["final_count"] == 1 else "FAIL"):
            raise ValueError("contract verdict differs from observed counter")
        observations[e["check"]] = e
    if wanted:
        raise ValueError("missing counter experiment rows")
    histories = {h: sorted({e["client_errno"] for e in events if e["boundary"] == h})
                 for h in PROTOCOL["boundaries"]}
    return {"caller_errno": histories, "shared_errno": len(set(histories["before"] + histories["after"])) == 1,
            "outcomes": {k: v["final_count"] for k, v in sorted(observations.items())},
            "goal_satisfied": {a: all(observations[f"{h}.{a}"]["final_count"] == 1
                               for h in PROTOCOL["boundaries"]) for a in PROTOCOL["actions"]}}


def verify(folder):
    meta, events = read_bundle(folder)
    if (meta["scenario_sha256"] != digest(PROTOCOL) or meta["scenario"] != PROTOCOL["id"]
            or not meta["complete"] or meta["classification"] != "actual_native_qnx"):
        raise ValueError("complete native evidence for this protocol is required")
    return measure(events)


def compare(first, second):
    measurements = [verify(folder) for folder in (first, second)]
    (left, rows), (right, repeated) = (read_bundle(folder) for folder in (first, second))
    if left["id"] == right["id"] or left["binary_sha256"] != right["binary_sha256"]:
        raise ValueError("comparison requires separate acquisitions of the same binary")
    def functional(events):
        return {e["check"]: {k:v for k,v in e.items() if k not in ("old_pid","new_pid")}
                for e in events}
    if measurements[0] != measurements[1] or functional(rows) != functional(repeated):
        raise ValueError("functional observations differ across acquisitions")
    return {"result":"MATCH", "trials":len(rows), "excluded_fields":["old_pid","new_pid"]}


def acquire(folder):
    ident = qnx.identity()
    spec = parse_json((OUT / "build.json").read_bytes())
    if spec["source_sha256"] != inputs() or spec["binary_sha256"] != {BINARY: qnx.sha(OUT / BINARY)}:
        raise ValueError("counter sources or executable differ from build receipt")
    folder.mkdir(parents=True, exist_ok=False)
    meta = {"format": 1, "id": "counter-" + uuid.uuid4().hex, "scenario": PROTOCOL["id"],
            "scenario_sha256": digest(PROTOCOL), "classification": "unavailable",
            "environment": {"target": ident, "compiler": spec["compiler"], "snapshot": True},
            "binary_sha256": spec["binary_sha256"], "complete": False,
            "reproduce": "python3 scripts/ambiguity.py run --output .continuum/new-counter-run"}
    write(folder / "build.json", spec)
    raw = folder / "runner.stdout"
    rows = folder / "events.jsonl"
    raw.touch()
    rows.touch()
    try:
        with qnx.guest_dir() as d:
            qnx.upload(OUT / BINARY, d + "/" + BINARY)
            meta["classification"] = "actual_native_qnx"
            with raw.open("wb") as stdout, (folder / "runner.stderr").open("wb") as stderr:
                qnx.remote("cd " + d + " && mkdir active && (./counter-lab; rc=$?; rmdir active; exit $rc)",
                           stdout=stdout, stderr=stderr, timeout=120)
        measure([parse_json(line) for line in raw.read_bytes().splitlines()])
        rows.write_bytes(raw.read_bytes())
        meta["complete"] = True
    finally:
        write(folder / "metadata.json", meta)
        seal_bundle(folder)
    print(json.dumps(verify(folder), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    sub.add_parser("run").add_argument("--output", type=Path, required=True)
    sub.add_parser("verify").add_argument("bundle", type=Path)
    cmp = sub.add_parser("compare")
    cmp.add_argument("first", type=Path)
    cmp.add_argument("second", type=Path)
    args = parser.parse_args()
    try:
        qnx.load()
        if args.command == "verify":
            print(json.dumps(verify(args.bundle), indent=2))
        elif args.command == "compare":
            print(json.dumps(compare(args.first,args.second), indent=2))
        elif args.command == "build":
            build()
        else:
            with qnx.run_lock():
                acquire(args.output)
    except (OSError, ValueError, sp.SubprocessError) as error:
        sys.exit(getattr(error, "stderr", None) or str(error))
