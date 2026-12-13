"""Finite, observable strong policies using universal hidden-state and outcome coverage."""
from collections import defaultdict, deque
from itertools import combinations
from .evidence import context, observation
from .model import enabled_set, goal, key, validate_model

SCOPE="Policy is relative to the declared finite model and evidence. No assurance of physical safety, observation authenticity, complete real-world fault coverage or certification."


def partition(pairs):
    groups=defaultdict(set)
    for label,state in pairs:
        groups[label].add(state)
    return {label:tuple(sorted(members)) for label,members in sorted(groups.items())}


def solve(m,ctx,enabled,roots,entry_proofs=None):
    known={key(b):b for b in roots.values()}
    limited=len(known)>m["limits"]["beliefs"]
    pending=deque(sorted(known)) if not limited else deque()
    moves=defaultdict(list)
    choice_count=0
    frontier=set()
    while pending:
        n=pending.popleft()
        members=known[n]
        if goal(m,members) or any(not m["states"][s]["invariant"] for s in members):
            continue
        for name,action in sorted(m["actions"].items()):
            if not set(action["requires"])<=enabled or not all(s in action["from"] for s in members):
                continue
            if choice_count>=m["limits"]["choices"]:
                limited=True
                frontier.add(n)
                break
            choice_count+=1
            evidence=[]
            pairs=[]
            for s in members:
                for edge in action["from"][s]:
                    t=edge["to"]
                    pairs.append((m["states"][t]["observation"],t))
                    evidence.append({"source":s,"outcome":edge["outcome"],"to":t,**observation(ctx,edge["check"])})
            children=partition(pairs)
            for b in children.values():
                dst=key(b)
                if dst not in known:
                    if len(known)>=m["limits"]["beliefs"]:
                        frontier.add(dst)
                        limited=True
                    else:
                        known[dst]=b
                        pending.append(dst)
            moves[n].append({"action":name,"branches":{o:key(b) for o,b in children.items()},"proof":evidence})
    def fixpoint(optimistic):
        ranks={n:0 for n,b in known.items() if goal(m,b)}
        policy={n:{"members":list(known[n]),"rank":0,"action":None,"branches":{},"proof":[]} for n in ranks}
        while True:
            wave={}
            for n in sorted(known.keys()-ranks.keys()):
                for option in moves[n]:
                    verdicts={e["verdict"] for e in option["proof"]}
                    if "FAIL" in verdicts or ("UNKNOWN" in verdicts and not optimistic):
                        continue
                    if all(dst in ranks for dst in option["branches"].values()):
                        rank=1+max(ranks[dst] for dst in option["branches"].values())
                    elif optimistic and ("UNKNOWN" in verdicts or any(dst in frontier for dst in option["branches"].values())):
                        rank=1
                    else:
                        continue
                    wave[n]={"members":list(known[n]),"rank":rank,**option}
                    break
            if not wave:
                return ranks,policy
            policy.update(wave)
            ranks.update({n:v["rank"] for n,v in wave.items()})
    ranks,policy=fixpoint(False)
    possible,_=fixpoint(True)
    initial_probes=entry_proofs if entry_proofs is not None else {
        s:observation(ctx,m["initial"][s]) for b in roots.values() for s in b}
    entry_checks={v["verdict"] for v in initial_probes.values()}
    entry_ids={key(b) for b in roots.values()}
    if "FAIL" in entry_checks:
        verdict="FAIL"
    elif not limited and any(n not in possible for n in entry_ids) and entry_checks=={"PASS"}:
        verdict="FAIL"
    elif entry_ids<=ranks.keys() and entry_checks=={"PASS"} and len(roots)<=m["limits"]["beliefs"]:
        verdict="PASS"
    else:
        verdict="INCONCLUSIVE"
    selected={}
    if verdict=="PASS":
        todo=list(entry_ids)
        while todo:
            n=todo.pop()
            if n not in selected:
                selected[n]=policy[n]
                todo.extend(policy[n]["branches"].values())
    return {"verdict":verdict,"policy":selected,"initial_belief":{o:list(b) for o,b in roots.items()},
            "initial_checks":initial_probes,"coverage":{"explored_beliefs":len(known),"evaluated_choices":choice_count,
                "frontier":sorted(frontier),"search_complete":not limited,
                "unknown_checks":sorted({e["check"] for options in moves.values() for op in options for e in op["proof"] if e["verdict"]=="UNKNOWN"}|
                                        {pr["check"] for pr in initial_probes.values() if pr["verdict"]=="UNKNOWN"})},
            "initial_actions":{n:moves[n] for n in sorted(entry_ids)},
            "_known":known,"_moves":moves}


def _analyze(m,ctx,enabled):
    roots=partition((ctx["visible"][s],s) for s in m["initial"])
    out=solve(m,ctx,enabled,roots)
    known,moves=out.pop("_known"),out.pop("_moves")
    witness=[]
    inspected=0
    # A blind spot can appear after an observed transition from a singleton start.
    # Use only reachable, confirmed choices. A path is a possible history, not a
    # statement that every policy must pass that belief.
    if out["verdict"]=="FAIL":
        queue=deque((label,b,[],{s:out["initial_checks"][s] for s in b}) for label,b in roots.items())
        visited=set()
        while queue and inspected<32:
            label,belief,path,proofs=queue.popleft()
            n=key(belief)
            if n in visited or any(v["verdict"]!="PASS" for v in proofs.values()):
                continue
            visited.add(n)
            if len(belief)>1:
                inspected+=1
                group=solve(m,ctx,enabled,{label:belief},proofs)
                perfect=solve(m,ctx,enabled,{s:(s,) for s in belief},proofs)
                if group["verdict"]=="FAIL" and perfect["verdict"]=="PASS":
                    witness.append({"members":list(belief),"shared_observation":label,"path":path,
                                    "available_actions":group["initial_actions"][n],
                                    "state_specific_actions":{s:perfect["policy"][s]["action"] for s in belief},
                                    "missing_information":"Which of the declared underlying histories produced this observation?",
                                    "state_contents":{s:m["states"][s] for s in belief}})
                    break
            for op in moves[n]:
                if any(p["verdict"]!="PASS" for p in op["proof"]):
                    continue
                for obs,child in op["branches"].items():
                    if child in visited or child not in known:
                        continue
                    dest=known[child]
                    evidence={p["to"]:p for p in op["proof"] if p["to"] in dest}
                    queue.append((obs,dest,[*path,{"from":n,"action":op["action"],"observation":obs,
                                                 "to":child,"evidence":list(evidence.values())}],evidence))
    out["coverage"]["blind_spot_beliefs_inspected"]=inspected
    out["coverage"]["blind_spot_witness_limit"]=32
    used=set()
    for step in out["policy"].values():
        if step["action"] is not None:
            used.update(m["actions"][step["action"]]["requires"])
    kinds={m["interventions"][name]["kind"] for name in used}
    status={"FAIL":"no_policy_in_declared_model","INCONCLUSIVE":"inconclusive"}.get(out["verdict"])
    if status is None:
        status="recoverable_after_diagnosis" if "information" in kinds else "recoverable_with_common_intervention" if kinds else "recoverable_with_current_observations"
    return {**out,"id":m["id"],"classification":ctx["classification"],"experiment":ctx["experiment"],"enabled":sorted(enabled),
            "used_interventions":sorted(used),"status":status,"blind_spot":bool(witness),"witness":witness,"assumptions":m["assumptions"],"limitations":[SCOPE]}


def analyze(model,bundle=None,enabled=()):
    validate_model(model)
    return _analyze(model,context(model,bundle),enabled_set(model,enabled))


def synthesize(model,bundle=None):
    validate_model(model)
    ctx=context(model,bundle)
    names=sorted(model["interventions"])
    cost=lambda subset:sum(model["interventions"][k]["cost"] for k in subset)
    subsets=sorted((subset for i in range(len(names)+1) for subset in combinations(names,i)),key=lambda subset:(cost(subset),len(subset),subset))
    candidates=[]
    for subset in subsets[:model["limits"]["intervention_sets"]]:
        report=_analyze(model,ctx,set(subset))
        measured=ctx["classification"] in {"actual_native_qnx","actual_host","recorded_native"} and set(subset)==set(report["used_interventions"])
        status={"PASS":"experimentally_validated" if measured else "model_validated",
                "FAIL":"rejected","INCONCLUSIVE":"inconclusive"}[report["verdict"]]
        candidates.append({"enabled":list(subset),"cost":cost(subset),"verdict":report["verdict"],"validation":status,"used_interventions":report["used_interventions"],"status":report["status"]})
    good=[c for c in candidates if c["verdict"]=="PASS"]
    best=min((c["cost"] for c in good),default=None)
    proved=best is not None and all(c["cost"]>=best or c["verdict"]=="FAIL" for c in candidates) and all(cost(subset)>=best for subset in subsets[len(candidates):])
    return {"id":model["id"],"classification":ctx["classification"],"candidates":candidates,"complete":len(candidates)==len(subsets),
            "minimum_cost":best if proved else None,"solutions":[c["enabled"] for c in good if c["cost"]==best],
            "tested_sets":len(candidates),"total_sets":len(subsets),"scope":SCOPE}
