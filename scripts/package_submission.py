"""Assemble the public portion of a local release from a clean checkout and the reviewed film."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def assemble(out, media):
    revision = run("git", "rev-parse", "HEAD", capture_output=True, text=True).stdout.strip()
    if run("git", "status", "--porcelain", capture_output=True).stdout:
        raise ValueError("commit the reviewed sources before packaging")
    if out.exists():
        raise ValueError("choose an unused destination")
    run(sys.executable, "scripts/audit_source.py")
    receipt = json.loads((ROOT / "demo/film/edition.json").read_text())
    for name, expected in receipt["sha256"].items():
        if hashlib.sha256((media / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"selected media differs from the reviewed edition: {name}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        package = Path(tmp) / "submission"
        package.mkdir()
        run("git", "archive", "--format=zip", "--prefix=continuum/", "-o", package / "continuum-source.zip", revision)
        for name in receipt["sha256"]:
            shutil.copyfile(media / name, package / name)
        for name in ("DEVPOST_SUBMISSION.md", "SUBMISSION_READINESS.md", "PUBLICATION.md"):
            shutil.copyfile(ROOT / "docs" / name, package / name)
        (package / "REVISION.txt").write_text(revision + "\n")
        run("npm", "--prefix", "frontend", "run", "build")
        run(sys.executable, "scripts/export_explorer.py", "--out", package / "workstation")
        cases = {
            "industrial": [],
            "counter-inspection": ["challenges/counter.json", "--bundle", "evidence/challenges/qnx-counter",
                                   "--enable", "inspect", "--certificate", "evidence/certificates/counter-diagnosis.json"],
            "sqlite-catalog": ["challenges/sqlite-catalog.json", "--bundle", "evidence/challenges/qnx-sqlite-catalog",
                               "--certificate", "evidence/certificates/sqlite-catalog.json"],
        }
        for name in ("git-pick","industrial-pair"):
            cases[name] = [f"challenges/{name}.json", "--bundle", f"evidence/challenges/qnx-{name}",
                           "--certificate", f"evidence/certificates/{name}.json"]
        cases["industrial-pair"].extend(["--enable","inspect"])
        for name, args in cases.items():
            run(sys.executable, "-m", "engine.passport", *args, "--source-revision", revision,
                "--require-native", "--output", package / "passports" / name)
        package.rename(out)
    return revision


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--media", type=Path, default=ROOT / "build/publish-film")
    args = parser.parse_args()
    print(assemble(args.out.resolve(), args.media.resolve()))
