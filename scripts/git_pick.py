"""Collect the frozen external Git sequencer workload on the pinned guest."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

import qnx
from engine.challenges.git_pick import BINARY, MODEL, SCRIPT, observations
from engine.evidence import seal_bundle
from engine.scenario import digest, parse_json, require


def acquire(folder):
    target = qnx.identity()
    script = qnx.ROOT / "integrations/git-pick/run.sh"
    require(qnx.sha(script) == SCRIPT, "experiment differs from frozen script")
    require(digest(parse_json((qnx.ROOT / "challenges/git-pick.json").read_bytes())) == MODEL, "model changed")
    binary = hashlib.sha256(qnx.remote("cat /system/bin/git", capture_output=True).stdout).hexdigest()
    require(binary == BINARY, "guest Git executable differs from freeze")
    folder.mkdir(parents=True, exist_ok=False)
    metadata = {"format": 1, "id": "pick-" + uuid.uuid4().hex, "classification": "actual_native_qnx",
                "scenario": "git-pick", "scenario_sha256": MODEL, "binary_sha256": {"git": binary},
                "complete": False, "environment": {"target": target, "compiler": "Preinstalled executable, compiler unknown"},
                "reproduce": "python3 scripts/git_pick.py --output .continuum/new-git-run"}
    build = {"binary_sha256": {"git": binary}, "source_sha256": {"integrations/git-pick/run.sh": SCRIPT}}
    (folder / "build.json").write_text(json.dumps(build, indent=2)+"\n")
    (folder / "events.jsonl").touch()
    try:
        with qnx.guest_dir() as guest:
            qnx.upload(script, guest + "/trial.sh")
            with (folder / "runner.stdout").open("wb") as stdout, (folder / "runner.stderr").open("wb") as stderr:
                qnx.remote("cd " + guest + " && sh trial.sh", stdout=stdout, stderr=stderr, timeout=60)
        raw = (folder / "runner.stdout").read_bytes()
        observations([parse_json(line) for line in raw.splitlines()])
        (folder / "events.jsonl").write_bytes(raw)
        metadata["complete"] = True
    finally:
        (folder / "metadata.json").write_text(json.dumps(metadata, indent=2)+"\n")
        seal_bundle(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    qnx.load()
    with qnx.run_lock():
        acquire(args.output)
