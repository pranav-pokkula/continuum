"""Run the frozen paired-schema trial against the authenticated QNX guest."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

import qnx
from engine.evidence import seal_bundle
from engine.scenario import digest, require

SOURCES = ("integrations/industrial-pair/trial.c", "native/runner/process.c", "native/runner/process.h",
           "native/include/continuum.h", "native/services/ipc.c", "native/services/state.c")
COMPILE = "cc -D_QNX_SOURCE -std=c11 -O2 -Wall -Wextra -Werror -I. trial.c process.c ipc.c state.c -o paired-runner"


def acquire(out):
    root = qnx.ROOT
    receipt = json.loads((root / "evidence/samples/qnx-industrial/build.json").read_bytes())
    binaries = {k: v for k, v in receipt["binary_sha256"].items() if k in ("sensor-v2", "controller-v2", "config-v1", "config-v2")}
    sources = dict(receipt["native_source_sha256"])
    sources[SOURCES[0]] = qnx.sha(root / SOURCES[0])
    require(all(qnx.sha(root / name) == value for name, value in sources.items()), "industrial sources differ")
    target = qnx.identity()
    compiler = qnx.remote("cc --version", capture_output=True, text=True).stdout.splitlines()[0]
    meta = dict(format=1, id="paired-" + uuid.uuid4().hex, scenario="industrial-pair", complete=False,
                classification="actual_native_qnx", binary_sha256=binaries,
                scenario_sha256=digest(json.loads((root / "challenges/industrial-pair.json").read_bytes())),
                environment=dict(target=target, compiler=compiler, service_compiler=receipt["compiler"]),
                reproduce="python3 scripts/industrial_pair.py --output .continuum/new-paired-run")
    out.mkdir(parents=True, exist_ok=False)
    (out / "events.jsonl").touch()
    try:
        with qnx.guest_dir() as guest:
            for name in SOURCES:
                qnx.upload(root / name, guest + "/" + Path(name).name)
            for name, expected in binaries.items():
                path = root / "build/native" / name
                require(qnx.sha(path) == expected, "service executable differs from reviewed build")
                qnx.upload(path, guest + "/" + name)
            qnx.remote("cd " + guest + " && " + COMPILE, timeout=90)
            binaries["paired-runner"] = hashlib.sha256(qnx.remote("cat " + guest + "/paired-runner", capture_output=True).stdout).hexdigest()
            with (out / "runner.stdout").open("wb") as stdout, (out / "runner.stderr").open("wb") as stderr:
                qnx.remote("cd " + guest + " && mkdir active && (./paired-runner; rc=$?; rmdir active; exit $rc)", stdout=stdout, stderr=stderr, timeout=150)
        (out / "events.jsonl").write_bytes((out / "runner.stdout").read_bytes())
        meta["complete"] = True
    finally:
        build = dict(binary_sha256=binaries, source_sha256=sources, command=COMPILE)
        for name, data in (("build.json", build), ("metadata.json", meta)):
            (out / name).write_text(json.dumps(data, indent=2) + "\n")
        seal_bundle(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    qnx.load()
    with qnx.run_lock():
        acquire(args.output)
