"""Issue and independently check full-state, bounded release policy witnesses."""
import argparse
import json
from pathlib import Path
from .evidence import read_bundle
from .native_adapter import INDUSTRIAL_SHA256, bind_native
from .scenario import digest, fields, load, parse_json, require, state_id

SCOPE = "Bounded release model with the supplied evidence and declared faults; no physical safety, model completeness or authenticity guarantee."


def context(s, folder):
    meta, rows = read_bundle(folder)
    require(meta["complete"] and meta["classification"] != "unavailable", "incomplete or unavailable acquisition")
    require(meta["scenario_sha256"] == digest(s) and meta["scenario"] == s["id"], "evidence/model mismatch")
    if meta["classification"] in {"actual_native_qnx","recorded_native"} or (
        meta["classification"] == "actual_host" and digest(s) == INDUSTRIAL_SHA256):
        rows = bind_native(s, rows)
    probes = {}
    for n, row in enumerate(rows, 1):
        if "check" in row:
            probes.setdefault(row["check"], []).append((n, row["verdict"]))
    header = {"format":"continuum.release-certificate.v1", "model_sha256":digest(s),
              "experiment":meta["id"], "evidence_class":meta["classification"],
              "manifest_sha256":digest(parse_json((Path(folder)/"manifest.json").read_bytes())),
              "binary_sha256":meta["binary_sha256"],"initial":s["initial"],"desired":s["desired"],
              "approved_recovery":s["approved_recovery"],"fault_budget":s["states"][s["initial"]]["fault_budget"],
              "assumptions":s["assumptions"],"scope":SCOPE}
    return header, probes


def confirmed(check, probes):
    if check is None:
        return None
    rows = probes.get(check, [])
    require(bool(rows) and all(v=="PASS" for _,v in rows), "missing or non-PASS contract: "+check)
    return {"check":check, "verdict":"PASS", "lines":[n for n,_ in rows]}


def issue(s, folder):
    from .planner import plan
    report=plan(s, folder)
    require(report["verdict"]=="PASS","only a verified policy can be certified")
    header,probes=context(s,folder)
    nodes={}
    for name in sorted({s["initial"],*report["policy"],*(b["to"] for step in report["policy"].values() for b in step["branches"])}):
        state=s["states"][name]
        step=report["policy"].get(name)
        branches={}
        if step:
            action=next(a for a in s["actions"] if (a["from"],a["id"])==(name,step["action"]))
            branches={label:{"to":e["to"],"observation":confirmed(e["check"],probes)} for label,e in action["outcomes"].items()}
        nodes[name]={"state_sha256":state_id(state),"rank":step["rank"] if step else 0,
                     "action":step["action"] if step else None,"branches":branches,
                     "health":confirmed(state["health"],probes)}
    candidate={**header,"nodes":nodes}
    verify(s,folder,candidate)
    return candidate


def verify(s,folder,cert):
    """Validate a supplied witness by following it; never search for a policy."""
    header,probes=context(s,folder)
    require(isinstance(cert,dict) and set(cert)==set(header)|{"nodes"},"invalid certificate envelope")
    for key,value in header.items():
        require(digest(cert[key])==digest(value),"certificate mismatch: "+key)
    nodes=cert["nodes"]
    require(type(nodes) is dict and len(nodes)<=s["limits"]["states"],"incorrect node set or budget")
    terminal={s["desired"],*s["approved_recovery"]}
    actions={(a["from"],a["id"]):a for a in s["actions"]}
    todo=[s["initial"]];visited=set();edge_count=0
    while todo:
        name=todo.pop()
        if name in visited: continue
        visited.add(name)
        require(name in nodes,"missing policy node: "+name)
        step=nodes[name];state=s["states"][name]
        fields(step,"state_sha256 rank action branches health","policy node")
        require(step["state_sha256"]==state_id(state),"persistent state or history identity mismatch")
        rank=step["rank"]
        require(type(rank) is int and 0<=rank<=len(nodes),"invalid progress rank")
        require(digest(step["health"])==digest(confirmed(state["health"],probes)),"incorrect health evidence")
        if name in terminal:
            require(rank==0 and step["action"] is None and step["branches"]=={},"invalid terminal")
            continue
        require(isinstance(step["action"],str),"missing action at "+name)
        a=actions.get((name,step["action"]))
        require(a is not None and rank>0,"unsupported action or nonterminal at rank zero")
        require(type(step["branches"]) is dict and step["branches"].keys()==a["outcomes"].keys(),
                "required environmental outcomes differ at "+name)
        for label,edge in a["outcomes"].items():
            dst=edge["to"];branch=step["branches"][label]
            expected={"to":dst,"observation":confirmed(edge["check"],probes)}
            require(digest(branch)==digest(expected),"transition or evidence mismatch: "+name+"/"+label)
            require(dst in nodes and isinstance(nodes[dst],dict) and type(nodes[dst].get("rank")) is int
                    and nodes[dst]["rank"]<rank,"rank fails to decrease: "+name+"/"+label)
            edge_count+=1;todo.append(dst)
    require(visited==nodes.keys(),"certificate contains unreachable nodes")
    require(edge_count<=s["limits"]["edges"],"witness exceeds edge budget")
    return {"result":"ACCEPTED","visited":len(visited),"outcomes":edge_count,"scope":SCOPE}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=["issue","verify"]);p.add_argument("model",type=Path)
    p.add_argument("evidence",type=Path);p.add_argument("certificate",type=Path);a=p.parse_args()
    try:
        s=load(a.model)
        if a.command=="issue":
            cert=issue(s,a.evidence)
            with a.certificate.open("x") as f:json.dump(cert,f,indent=2);f.write("\n")
        else:
            cert=parse_json(a.certificate.read_bytes())
        print(json.dumps(verify(s,a.evidence,cert),indent=2))
    except (ValueError,OSError) as e:
        p.exit(1,"REJECTED: "+str(e)+"\n")


if __name__=="__main__":main()
