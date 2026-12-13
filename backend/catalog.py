"""Catalog and projections shared by the local API and static exporter."""
import json
from pathlib import Path

from engine.baselines import compare
from engine.evidence import read_bundle
from engine.planner import plan
from engine.scenario import load

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "scenarios/examples"


def scenario(sid):
    for path in sorted(SCENARIOS.glob("*.json")):
        if path.stem == sid:
            return load(path)
    raise KeyError("unknown scenario")


def sources(sid):
    s = scenario(sid)
    options = {"none": ("No observations", "unavailable", None)}
    fixture = ROOT / "scenarios/fixtures" / sid
    if fixture.is_dir():
        options["fixture"] = ("Synthetic reference fixture", "synthetic_fixture", fixture)
    for path in sorted((ROOT / "evidence/samples").iterdir()):
        if not (path / "metadata.json").is_file():
            continue
        # Read only inventory fields here. Analysis always verifies integrity in full.
        meta = json.loads((path / "metadata.json").read_text())
        if meta["scenario"] == s["id"]:
            cls = meta["classification"]
            label = "Recorded QNX experiment" if cls in {"actual_native_qnx", "recorded_native"} else "Recorded host rehearsal"
            options[path.name] = (label, cls, path)
    return options


def catalog():
    rows = []
    for path in sorted(SCENARIOS.glob("*.json")):
        s = load(path)
        options = sources(s["id"])
        bundles = [{"id": key, "label": label, "classification": cls}
                   for key, (label, cls, _) in options.items()]
        rows.append({"id": s["id"], "title": s["title"], "bundles": bundles,
                     "default_bundle": next(reversed(options))})
    return {"mode": "local", "scenarios": rows}


def analysis(sid, key, run=None):
    s = scenario(sid)
    if run is None:
        options = sources(sid)
        if key not in options:
            raise KeyError("unknown evidence source")
        directory = options[key][2]
    else:
        directory = run
    result = plan(s, directory)
    result["baselines"] = compare(s, result)
    if directory:
        metadata, events = read_bundle(directory)
        manifest = json.loads((Path(directory) / "manifest.json").read_text())
        integrity = "verified"
    else:
        metadata, events, manifest, integrity = None, [], None, "unavailable"
    return {"scenario": s, "report": result, "metadata": metadata, "events": events,
            "bundle": key, "manifest": manifest, "integrity": integrity}
