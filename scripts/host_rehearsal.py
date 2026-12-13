#!/usr/bin/env python3
"""Run the C application and runner in isolated POSIX processes on the host."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.evidence import seal_bundle
from engine.scenario import digest, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    compiler = os.environ.get("CC", "cc")
    flags = [compiler, "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-D_DARWIN_C_SOURCE", "-Wall", "-Wextra", "-Werror",
             "-Inative/include", "-Itests/posix", "-O2"]
    common = ["native/services/state.c", "tests/posix/transport.c"]
    from engine.native_adapter import require_supported
    spec = load(ROOT / "scenarios/examples/industrial.json")
    require_supported(spec)
    metadata = {"format": 1, "id": "host-" + uuid.uuid4().hex, "scenario": spec["id"],
                "scenario_sha256": digest(spec), "classification": "actual_host", "complete": False,
                "environment": {"host": platform.system() + " " + platform.machine(),
                                "transport": "Unix domain sockets, POSIX test service loop",
                                "suite": "all", "native_qnx": False},
                "binary_sha256": {}, "reproduce": "python3 scripts/host_rehearsal.py --output .continuum/new-host-run"}
    events = out / "events.jsonl"
    events.touch()
    try:
        with tempfile.TemporaryDirectory(prefix="continuum-host-") as tmp:
            target = Path(tmp)
            with (out / "build.txt").open("w") as log:
                log.write(sp.check_output([compiler, "--version"], text=True).splitlines()[0] + "\n")
                def build(name, sources):
                    cmd = [*flags, *sources, *common, "-o", str(target / name)]
                    log.write(" ".join(cmd[:-1]) + " " + name + "\n")
                    log.flush()
                    sp.run(cmd, cwd=ROOT, stdout=log, stderr=log, check=True)
                    metadata["binary_sha256"][name] = hashlib.sha256((target / name).read_bytes()).hexdigest()
                build("continuum-runner", ["native/runner/main.c", "native/runner/process.c"])
                for role in ("sensor", "controller", "config"):
                    for version in (1, 2):
                        build(f"{role}-v{version}", [f"-DSERVICE_ROLE={role.upper()}", f"-DSERVICE_VERSION={version}",
                                                     "tests/posix/service.c", "native/services/workload.c"])
            with events.open("wb") as stdout, (out / "runner.stderr").open("wb") as stderr:
                sp.run(["./continuum-runner", "all"], cwd=tmp, stdout=stdout, stderr=stderr, check=True, timeout=180)
            if list(target.glob("experiment.*")):
                raise ValueError("application experiment directory remained after cleanup")
        sp.run([sys.executable, "native/tests/verify_run.py", str(events)], check=True, cwd=ROOT)
        metadata["complete"] = True
    finally:
        (out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
        seal_bundle(out)
    print("Recorded host application test at", out)

if __name__ == "__main__":
    main()
