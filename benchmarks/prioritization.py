"""Offline evidence-acquisition order comparison, using only disclosed answers to select probes."""
from collections import deque
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.challenges import load_model
from engine.challenges.planner import _analyze
from engine.evidence import read_bundle


def dependency_order(m, installed):
    checks=list(m["initial"].values())
    todo=deque(m["initial"])
    seen=set()
    while todo:
        source=todo.popleft()
        if source in seen:
            continue
        seen.add(source)
        for action in m["actions"].values():
            if set(action["requires"])<=set(installed):
                for e in action["from"].get(source,[]):
                    checks.append(e["check"])
                    todo.append(e["to"])
    return list(dict.fromkeys(checks))


def report(m,installed,answers):
    ctx={"experiment":"budget-replay","classification":"synthetic_fixture","probes":answers,
         "visible":{s:m["states"][s]["observation"] for s in m["initial"]}}
    return _analyze(m,ctx,set(installed))


def select(m, installed, answers, candidates):
    # Prefer a probe that could settle the current decision. If a single probe
    # cannot settle it, use initial applicability then breadth-first dependency order.
    initial=set(m["initial"].values())
    def score(c):
        outcomes=[report(m,installed,{**answers,c:{"verdict":v,"lines":[1]}})["verdict"]
                  for v in ("PASS","FAIL")]
        return sum(v!="INCONCLUSIVE" for v in outcomes),c in initial
    return max(candidates,key=score)


def experiment(m,case,truth,mode,seed):
    checks=dependency_order(m,case["installed"])
    if mode=="fixed":
        checks.sort()
    elif mode=="random":
        random.Random(seed).shuffle(checks)
    answers={}
    at_budget="INCONCLUSIVE"
    history=[]
    for i in range(1,len(checks)+1):
        remaining=[k for k in checks if k not in answers]
        key=select(m,case["installed"],answers,remaining) if mode=="adaptive" else remaining[0]
        answers[key]={"verdict":truth.get(key,"UNKNOWN"),"lines":[1]}
        verdict=report(m,case["installed"],answers)["verdict"]
        history.append(key)
        if i<=6:
            at_budget=verdict
        if verdict!="INCONCLUSIVE":
            return {"case":case["id"],"mode":mode,"seed":seed,"queries":i,"at_six":at_budget,
                    "terminal":verdict,"order":history}
    return {"case":case["id"],"mode":mode,"seed":seed,"queries":len(history),"at_six":at_budget,
            "terminal":"INCONCLUSIVE","order":history}


def main():
    method=json.loads((ROOT/"benchmarks/method.json").read_text())
    rows=[]
    for case in method["cases"]:
        name=case["workload"]
        m=load_model(ROOT/"challenges"/(name+".json"))
        _,events=read_bundle(ROOT/"challenges/fixtures"/name)
        truth={e["check"]:e["verdict"] for e in events if e["check"] not in case["remove"]}
        truth.update({c:"FAIL" for c in case["fail"]})
        for mode in ("fixed","random","dependency","adaptive"):
            for seed in (range(16) if mode=="random" else [0]):
                rows.append(experiment(m,case,truth,mode,seed))
    counts={}
    for mode in ("fixed","random","dependency","adaptive"):
        subset=[r for r in rows if r["mode"]==mode]
        counts[mode]={"trials":len(subset),"conclusive_after_six":sum(r["at_six"]!="INCONCLUSIVE" for r in subset),
                      "total_queries_until_conclusive_or_exhausted":sum(r["queries"] for r in subset)}
    expected={c["id"]:c["expected_current"] for c in method["cases"]}
    disagreements=[r for r in rows if r["terminal"]!=expected[r["case"]]]
    print(json.dumps({"classification":"offline authored fixture replay","budget":6,"summary":counts,
                      "terminal_disagreements":len(disagreements),"trials":rows},indent=2))


if __name__=="__main__":
    main()
