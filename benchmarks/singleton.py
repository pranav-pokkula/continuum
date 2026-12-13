"""Compare full information release graphs with an injectively observed belief model."""
import collections
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.challenges.model import validate_model
from engine.challenges.planner import solve
from engine.planner import analyse
from engine.scenario import digest, load


def project(s, status):
    terminal = {s["desired"], *s["approved_recovery"]}
    initial = s["initial"]
    states, actions, probes = {}, {}, {}
    for name, st in s["states"].items():
        states[name] = dict(versions=st["versions"], observation=name, invariant=True,
                            persistent={**st["persistent"], "release_state": digest(st),
                                        "terminal": str(name in terminal)})
    def proof(check, keys):
        observed = {status.get(k, "UNKNOWN") for k in keys if k}
        verdict = "FAIL" if "FAIL" in observed else "UNKNOWN" if "UNKNOWN" in observed else "PASS"
        probes[check] = dict(verdict=verdict, lines=[])
    proof("entry", [s["states"][initial]["health"]])
    for act in s["actions"]:
        source = act["from"]
        edges = []
        actions.setdefault(act["id"], dict(requires=[], **{"from": {}}))["from"][source] = edges
        for outcome, edge in act["outcomes"].items():
            to = edge["to"]
            check = f"edge.{len(probes)}"
            proof(check, [s["states"][source]["health"], edge["check"], s["states"][to]["health"]])
            edges.append(dict(to=to, check=check, outcome=outcome))
    model = dict(format=1, id=s["id"], components={k:list(v["versions"]) for k,v in s["services"].items()},
                 initial={initial:"entry"}, goal={"terminal":"True"}, invariant="Preserve validated release graph",
                 fault_budget=s["states"][initial]["fault_budget"], assumptions=s["assumptions"],
                 limits=dict(beliefs=4096, choices=8192, intervention_sets=1), interventions={}, states=states, actions=actions)
    return solve(validate_model(model), {"probes":probes}, set(), {initial:(initial,)})


def evaluate():
    results = {}
    for name in ("industrial", "relay"):
        s = load(ROOT / f"scenarios/examples/{name}.json")
        keys = {edge["check"] for a in s["actions"] for edge in a["outcomes"].values()}
        keys.update(state["health"] for state in s["states"].values() if state["health"])
        counts = collections.Counter()
        discrepancies = []
        variants = [{}] + [{k:v} for k in sorted(keys) for v in ("UNKNOWN","FAIL")]
        variants.extend({u:"UNKNOWN", f:"FAIL"} for u in sorted(keys) for f in sorted(keys) if u != f)
        for changes in variants:
            statuses = dict.fromkeys(keys, "PASS")
            statuses.update(changes)
            rows = [dict(check=k,verdict=v,observed="finite comparison") for k,v in statuses.items()]
            release = analyse(s, rows, "synthetic_fixture", "projection")
            belief = project(s, statuses)
            pair = (release["verdict"], belief["verdict"])
            counts[" / ".join(pair)] += 1
            if pair[0] != pair[1]:
                discrepancies.append(dict(changes=changes, release=pair[0], belief=pair[1]))
        results[name] = dict(comparisons=sum(counts.values()), release_then_belief=dict(counts), discrepancies=discrepancies)
    return results


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
