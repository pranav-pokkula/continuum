"""Clean rebuild of POSIX host workload, compared to the designated recorded sample."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import plan
from engine.evidence import read_bundle
from engine.scenario import load


def main():
    reference = ROOT / "evidence/samples/host-industrial"
    _, expected = read_bundle(reference)
    with tempfile.TemporaryDirectory(prefix="cont-clean-rehearsal-") as work:
        stage = Path(work)
        for name in ("engine","native","scenarios/examples","tests/posix"):
            shutil.copytree(ROOT/name, stage/name, ignore=shutil.ignore_patterns("__pycache__"))
        (stage/"scripts").mkdir()
        shutil.copyfile(ROOT/"scripts/host_rehearsal.py", stage/"scripts/host_rehearsal.py")
        fresh = stage/"fresh"
        process = subprocess.run([sys.executable,"scripts/host_rehearsal.py","--output","fresh"],
                                 cwd=stage, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=180)
        if process.returncode:
            stderr = fresh/"runner.stderr"
            print(stderr.read_text() if stderr.exists() else process.stderr, file=sys.stderr)
            return process.returncode
        meta, observed = read_bundle(fresh)
        def without_pids(rows):
            return [{k:v for k,v in row.items() if k != "pids"} for row in rows]
        if without_pids(expected) != without_pids(observed):
            raise ValueError("rehearsal differs from reference after excluding runtime PIDs")
        scenario = load(stage/"scenarios/examples/industrial.json")
        before, after = plan(scenario,reference), plan(scenario,fresh)
        if before["policy"] != after["policy"] or before["verdict"] != after["verdict"]:
            raise ValueError("clean-build policy or release verdict differs from reference")
        print(json.dumps({"classification":meta["classification"],"events":len(observed),"non_pid_fields":"identical",
                          "policy":"identical","verdict":after["verdict"],"evidenced_edges":after["coverage"]["evidenced_edges"]},indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
