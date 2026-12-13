#!/usr/bin/env python3
"""Export reviewed, sealed example evidence alongside the built read-only workstation."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.research import counter
from backend.passports import CASES, observations, passport, render_html
from backend.catalog import analysis, catalog, scenario, sources


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build/explorer")
    args = parser.parse_args()
    dist = ROOT / "frontend/dist"
    if not (dist / "index.html").is_file():
        parser.error("build the workstation first using npm ci and npm run build in frontend/")
    out = args.out.resolve()
    if out.exists():
        parser.error("choose a new destination")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        package = Path(temporary) / "site"
        shutil.copytree(dist, package)
        entry = package / "index.html"
        doc = entry.read_text()
        marker = 'name="continuum-mode" content="local"'
        if marker not in doc:
            raise ValueError("built entry point has no recognized local-mode marker")
        entry.write_text(doc.replace(marker, 'name="continuum-mode" content="static"'))
        index = catalog()
        index["mode"] = "static"
        for item in index["scenarios"]:
            sid = item["id"]
            base = package / "data" / sid
            write(base / "scenario.json", scenario(sid))
            for key, (_, _, directory) in sources(sid).items():
                write(base / (key + ".json"), analysis(sid, key))
                if directory:
                    shutil.copytree(directory, base / "bundles" / key)
        for key in CASES:
            base = package / "data/passports" / key
            document = passport(key)
            write(base / "passport.json", document)
            write(base / "evidence.json", observations(key))
            (base / "index.html").write_text(render_html(document))
        write(package / "data/catalog.json", index)
        write(package / "data/research/counter.json", counter())
        shutil.copytree(ROOT / "docs/codelab", package / "docs/codelab")
        # Preserve the tutorial's repository-relative links in the static package.
        for name in ("REPRODUCTION.md", "QNX_TECHNOLOGIES.md", "SCENARIOS.md", "VALIDATION.md", "TRANSPORT.md"):
            shutil.copy(ROOT / "docs" / name, package / "docs" / name)
        for run in ("qnx-counter", "qnx-counter-repeat"):
            source = ROOT / "evidence/challenges" / run
            shutil.copytree(source, package / "evidence/challenges" / run)
        for rel in ("native/ambiguity/record.c", "native/ambiguity/tests/mutation-final.json"):
            (package / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, package / rel)
        shutil.copy(ROOT / "EVIDENCE_INDEX.md", package)
        (package / "codelab").mkdir()
        (package / "codelab/index.html").write_text(
            '<!doctype html><html lang="en"><meta charset="utf-8"><title>CONTINUUM tutorial</title>'
            '<meta http-equiv="refresh" content="0;url=../docs/codelab/">'
            '<a href="../docs/codelab/">Open the CONTINUUM codelab</a></html>')
        if (ROOT / "THIRD_PARTY_NOTICES.md").is_file():
            shutil.copy(ROOT / "THIRD_PARTY_NOTICES.md", package)
        shutil.copy(ROOT / "LICENSE", package)
        package.rename(out)
    print(f"Read-only explorer: {out}")


if __name__ == "__main__":
    main()
