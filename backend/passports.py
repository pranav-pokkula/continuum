"""Read-only, allowlisted releases exposed by the workstation and static export."""
from pathlib import Path

from engine.evidence import read_bundle
from engine.passport import build_passport, render_html

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "industrial": ("Industrial release", "scenarios/examples/industrial.json",
                   "evidence/samples/qnx-industrial", "evidence/certificates/industrial.json", ()),
    "counter": ("Counter with inspection", "challenges/counter.json",
                "evidence/challenges/qnx-counter", "evidence/certificates/counter-diagnosis.json", ("inspect",)),
    "industrial-pair": ("Industrial schema inspection", "challenges/industrial-pair.json",
                        "evidence/challenges/qnx-industrial-pair", "evidence/certificates/industrial-pair.json", ("inspect",)),
    "git-pick": ("Git conflict recovery", "challenges/git-pick.json",
                 "evidence/challenges/qnx-git-pick", "evidence/certificates/git-pick.json", ()),
    "counter-blind": ("Counter without intervention", "challenges/counter.json",
                      "evidence/challenges/qnx-counter", None, ()),
    "industrial-unobserved": ("Industrial release without evidence", "scenarios/examples/industrial.json",
                              None, None, ()),
}


def definition(key):
    if key not in CASES:
        raise KeyError("Unknown passport example")
    return CASES[key]


def passport(key):
    _, model, bundle, proof, enabled = definition(key)
    return build_passport(ROOT / model, ROOT / bundle if bundle else None,
                          certificate_path=ROOT / proof if proof else None, enabled=enabled)


def observations(key):
    _, _, bundle, _, _ = definition(key)
    if not bundle:
        return {"metadata": None, "events": []}
    metadata, events = read_bundle(ROOT / bundle)
    return {"metadata": metadata, "events": events}


def report(key):
    return render_html(passport(key))
