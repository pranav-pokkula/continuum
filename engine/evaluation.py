"""Frozen modeled cases. Each case applies auditable changes to an authored fixture."""
from pathlib import Path
import hashlib
import json
from .baselines import compare
from .planner import analyse
from .scenario import load, validate_scenario
from .evidence import read_bundle

ROOT = Path(__file__).resolve().parents[1]


def evaluate():
    directory = ROOT / "scenarios/evaluation"
    hashes = json.loads((directory / "freeze.json").read_text())
    for rel, expected in hashes.items():
        path = ROOT / rel
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"held-out input changed since freeze: {rel}")
    cases = json.loads((directory / "cases.json").read_text())["cases"]
    results = []
    counts = {}
    for case in cases:
        base = case["base"]
        s = load(ROOT / "scenarios/examples" / (base + ".json"))
        _, events = read_bundle(ROOT / "scenarios/fixtures" / base)
        events = [e for e in events if e["check"] not in case.get("missing", [])]
        for event in events:
            if event["check"] in case.get("outcomes", {}):
                event["verdict"] = case["outcomes"][event["check"]]
                event["observed"] = f"Authored evaluation outcome {event['verdict']}"
        keep = []
        for a in s["actions"]:
            selector = a["from"] + ":" + a["id"]
            if selector in case.get("normal_only", []):
                a["outcomes"] = {"normal":a["outcomes"]["normal"]}
            if selector not in case.get("remove", []):
                keep.append(a)
        s["actions"] = keep
        if "limits" in case:
            s["limits"] = case["limits"]
        if "loop_at" in case:
            n = case["loop_at"]
            s["actions"].append({"id":"retry-loop","kind":"probe","service":next(iter(s["services"])),
                                 "from":n,"outcomes":{"normal":{"to":n,"check":"loop.observed"}}})
            s["checks"]["loop.observed"]={"contract":s["states"][n]["contracts"][0],"expected":"State remains unresolved."}
            events.append({"check":"loop.observed","verdict":"PASS","observed":"Synthetic retry returns to the same state."})
        validate_scenario(s)
        r = analyse(s,events,"synthetic_fixture",case["id"])
        outputs = compare(s,r)
        expected = case["expected"]
        results.append({"id":case["id"],"expected":expected,"outcomes":outputs,"explored_states":r["coverage"]["explored_states"],
                        "unexplored_states":len(r["coverage"]["unexplored_states"]), "observed_checks":len(events)})
        for method, actual in outputs.items():
            counter = counts.setdefault(method, {"matched":0,"pass":0,"fail":0,"inconclusive":0,
                                                 "unsafe_accept":0,"false_reject":0,"definitive_on_unknown":0})
            counter["matched"] += actual == expected
            counter[actual.lower()] += 1
            counter["unsafe_accept"] += actual == "PASS" and expected == "FAIL"
            counter["false_reject"] += actual == "FAIL" and expected == "PASS"
            counter["definitive_on_unknown"] += actual != "INCONCLUSIVE" and expected == "INCONCLUSIVE"
    return {"classification":"synthetic_fixture","case_count":len(cases),
            "expectations_met":all(r["outcomes"]["recoverability"] == r["expected"] for r in results),
            "denominators": {v:sum(c["expected"] == v for c in cases) for v in ("PASS","FAIL","INCONCLUSIVE")},
            "counts":counts,"cases":results, "limitations":["Authored by the implementer; held out from unit development, not blind.",
                                                         "Each row is a finite modeled case; no native timing or reproduction estimates."]}
