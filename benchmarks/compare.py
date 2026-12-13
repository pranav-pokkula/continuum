"""Run the frozen challenge comparisons. All cases use synthetic evidence."""
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.challenges import analyze, certify, load_model, synthesize, verify_certificate
from engine.evidence import read_bundle, seal_bundle


def combine(statuses):
    ratings = set(statuses)
    if "FAIL" in ratings:
        return "FAIL"
    return "PASS" if ratings == {"PASS"} else "INCONCLUSIVE"


def full_state(model, probes, installed):
    """A separate perfect-information backwards reachability oracle."""
    starts = combine(probes.get(k,"UNKNOWN") for k in model["initial"].values())
    if starts != "PASS":
        return starts

    def winning(allowed):
        won = {s for s,state in model["states"].items() if state["invariant"] and
               all(state["persistent"][k] == v for k,v in model["goal"].items())}
        while True:
            last = set(won)
            for action in model["actions"].values():
                if not set(action["requires"]) <= set(installed):
                    continue
                for state, edges in action["from"].items():
                    if model["states"][state]["invariant"] and all(
                         e["to"] in last and probes.get(e["check"],"UNKNOWN") in allowed for e in edges):
                        won.add(state)
            if last == won:
                return set(model["initial"]) <= won
    if winning({"PASS"}):
        return "PASS"
    return "INCONCLUSIVE" if winning({"PASS","UNKNOWN"}) else "FAIL"


def one(case, nominal, dest):
    model = load_model(ROOT / "challenges" / (case["workload"]+".json"))
    meta, rows = read_bundle(ROOT / "challenges/fixtures" / case["workload"])
    data = [dict(row) for row in rows if row["check"] not in case["remove"]]
    for row in data:
        if row["check"] in case["fail"]:
            row.update(verdict="FAIL",observed="Authored adverse benchmark observation")
    dest.mkdir()
    meta["id"] = case["id"]
    (dest/"metadata.json").write_text(json.dumps(meta))
    (dest/"events.jsonl").write_text("".join(json.dumps(r)+"\n" for r in data))
    seal_bundle(dest)
    probes = {r["check"]:r["verdict"] for r in data}
    current = analyze(model,dest,case["installed"])
    solutions = synthesize(model,dest)
    eligible = [c for c in solutions["candidates"] if set(case["installed"]) <= set(c["enabled"])]
    passed = [c for c in eligible if c["verdict"] == "PASS"]
    chosen = min(passed,key=lambda c:(c["cost"],c["enabled"])) if passed else None
    certificate = None
    if chosen:
        certificate = verify_certificate(model,dest,certify(model,dest,chosen["enabled"]))
    f = "PASS" if certificate and certificate["accepted"] else (
        "FAIL" if solutions["complete"] and all(c["verdict"]=="FAIL" for c in eligible) else "INCONCLUSIVE")
    order = tuple(TopologicalSorter(nominal["dependencies"]).static_order())
    methods = {"A":combine([probes.get(nominal["final_check"],"UNKNOWN")]),
               "B":"PASS" if set(order)==set(model["components"]) else "INCONCLUSIVE",
               "C":combine(probes.get(k,"UNKNOWN") for k in nominal["version_checks"]),
               "D":full_state(model,probes,case["installed"]), "E":current["verdict"],"F":f}
    return {"id":case["id"], "expected_current":case["expected_current"],"expected_catalog":case["expected_catalog"],
            "methods":methods,"blind_spot":current["blind_spot"],"explored_beliefs":current["coverage"]["explored_beliefs"],
            "evaluated_choices":current["coverage"]["evaluated_choices"],"candidate_sets":len(eligible),
            "selected":chosen,"certificate":certificate and certificate["result"]}


def main():
    method = Path(__file__).with_name("method.json")
    frozen = method.with_suffix(".sha256").read_text().split()[0]
    if hashlib.sha256(method.read_bytes()).hexdigest() != frozen:
        sys.exit("method differs from its frozen definition")
    spec = json.loads(method.read_bytes())
    with tempfile.TemporaryDirectory() as d:
        results = [one(c,spec["nominal"][c["workload"]],Path(d)/c["id"]) for c in spec["cases"]]
    counts = {}
    for name in "ABCDEF":
        ref = "expected_catalog" if name=="F" else "expected_current"
        pairs = [(r["methods"][name],r[ref]) for r in results]
        counts[name] = {"matched":sum(a==b for a,b in pairs),
                        "false_approval":pairs.count(("PASS","FAIL")), "false_rejection":pairs.count(("FAIL","PASS")),
                        "conclusive_on_unknown":sum(a!="INCONCLUSIVE" and b=="INCONCLUSIVE" for a,b in pairs)}
    print(json.dumps({"method_sha256":frozen,"classification":spec["class"],"cases":results,"counts":counts,
                      "limitations":spec["limits"]},indent=2))


if __name__ == "__main__":
    main()
