"""Acquire the registered SQLite catalog challenge on the authenticated disposable guest."""
import argparse
import hashlib
import json
import uuid
from pathlib import Path
import qnx
from engine.evidence import seal_bundle
from engine.scenario import digest

ROOT=qnx.ROOT
SCRIPT=ROOT/"native/sqlite_catalog/run.sh"
MODEL=ROOT/"challenges/sqlite-catalog.json"


def acquire(out):
    target=qnx.identity()
    out.mkdir(parents=True,exist_ok=False)
    with qnx.guest_dir() as guest:
        qnx.upload(SCRIPT,guest+"/run.sh")
        version=qnx.remote("sqlite3 -version",capture_output=True,text=True).stdout.strip()
        binary=qnx.remote("command -v sqlite3",capture_output=True,text=True).stdout.strip()
        if binary!="/system/bin/sqlite3":
            raise ValueError("unexpected guest SQLite executable")
        binary_hash=hashlib.sha256(qnx.remote("cat /system/bin/sqlite3",capture_output=True).stdout).hexdigest()
        raw=qnx.remote("cd "+guest+" && sh ./run.sh",capture_output=True,timeout=60)
    warning=b"WARNING: attempt to configure SQLite after initialization."
    events=b"".join(line for line in raw.stdout.splitlines(keepends=True) if line.rstrip()!=warning)
    for name,data in [('events.jsonl',events),('runner.stdout',events),('sqlite.stdout',raw.stdout),('runner.stderr',raw.stderr)]:
        (out/name).write_bytes(data)
    hashes={"sqlite3":binary_hash}
    spec={"binary_sha256":hashes,"source_sha256":{"native/sqlite_catalog/run.sh":qnx.sha(SCRIPT)}}
    meta={"format":1,"id":"catalog-"+uuid.uuid4().hex,"scenario":"sqlite-catalog","scenario_sha256":digest(json.loads(MODEL.read_bytes())),
          "classification":"actual_native_qnx","binary_sha256":hashes,"complete":len(events.splitlines())==4,
          "environment":{"target":target,"compiler":"Preinstalled guest executable; build compiler unknown","sqlite":version},
          "reproduce":"python3 scripts/sqlite_catalog.py --output .continuum/new-catalog-run"}
    for name,obj in [('build.json',spec),('metadata.json',meta)]:
        (out/name).write_text(json.dumps(obj,indent=2)+'\n')
    seal_bundle(out)
    print(events.decode(),end='')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    qnx.load()
    with qnx.run_lock():
        acquire(args.output)
