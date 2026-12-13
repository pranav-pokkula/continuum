"""Verify a proposed recovery witness against external inputs. This module does no policy search."""
from collections import defaultdict
from ..scenario import digest, fields, require
from .model import enabled_set, key, validate_model
from .evidence import context, observation

SCOPE="Bounded recovery relative to this supplied challenge and acquisition; no physical safety, completeness, authenticity or certification guarantee."


def header(model,ctx,enabled):
    return {"format":"continuum.belief-certificate.v1","model_sha256":digest(model),"model_id":model["id"],
            "classification":ctx["classification"],"experiment":ctx["experiment"],"binary_sha256":ctx["binary_sha256"],
            "manifest_sha256":ctx["manifest_sha256"],"evidence_sha256":ctx["evidence_sha256"],"enabled":sorted(enabled),
            "fault_budget":model["fault_budget"],"goal":model["goal"],"invariant":model["invariant"],"assumptions":model["assumptions"],"scope":SCOPE}


def verify_certificate(model,bundle,certificate):
    validate_model(model)
    require(type(certificate) is dict,"certificate must be an object")
    enabled=enabled_set(model,certificate.get("enabled"))
    ctx=context(model,bundle)
    require(ctx["complete"],"complete evidence required")
    expected=header(model,ctx,enabled)
    require(certificate.keys()==expected.keys()|{"initial","initial_proofs","nodes"},"incorrect certificate structure")
    for k in expected:
        require(digest(certificate[k])==digest(expected[k]),"wrong certificate "+k)
    roots=defaultdict(list)
    initial_proofs={}
    for s,c in model["initial"].items():
        roots[ctx["visible"][s]].append(s)
        p=observation(ctx,c)
        require(p["verdict"]=="PASS","unverified initial history: "+s)
        initial_proofs[s]=p
    require(digest(certificate["initial_proofs"])==digest(initial_proofs),"incorrect initial evidence")
    require(digest(certificate["initial"])==digest({o:sorted(ss) for o,ss in roots.items()}),"wrong initial observation partition")
    nodes=certificate["nodes"]
    require(type(nodes) is dict and 0<len(nodes)<=model["limits"]["beliefs"],"invalid policy node budget")
    todo=[tuple(sorted(ss)) for ss in roots.values()]
    visited=set()
    choice_count=0
    while todo:
        members=todo.pop()
        n=key(members)
        if n in visited:
            continue
        visited.add(n)
        require(n in nodes,"missing reachable belief "+n)
        step=nodes[n]
        fields(step,"members identities rank action branches proof","belief node")
        require(step["members"]==list(members),"hidden states collapsed at "+n)
        require(digest(step["identities"])==digest({s:digest(model["states"][s]) for s in members}),"persistent state identity mismatch")
        require(type(step["rank"]) is int and 0<=step["rank"]<=len(nodes),"invalid progress rank")
        require(all(model["states"][s]["invariant"] for s in members),"unsafe state in policy")
        terminal=all(all(model["states"][s]["persistent"].get(k)==v for k,v in model["goal"].items()) for s in members)
        if terminal:
            require(step["rank"]==0 and step["action"] is None and step["branches"]=={} and step["proof"]==[],"incorrect terminal")
            continue
        choice_count+=1
        require(type(step["action"]) is str and step["action"] in model["actions"] and step["rank"]>0,"unjustified terminal or unsupported action")
        action=model["actions"][step["action"]]
        require(set(action["requires"])<=enabled,"missing intervention")
        children=defaultdict(set)
        proofs=[]
        for source in members:
            require(source in action["from"],"operation unsupported in hidden state "+source)
            for e in action["from"][source]:
                dst=e["to"]
                p=observation(ctx,e["check"])
                require(p["verdict"]=="PASS" and p["lines"],"unsupported observation "+e["check"])
                require(model["states"][dst]["invariant"],"invariant fails after outcome "+e["outcome"])
                proofs.append({"source":source,"outcome":e["outcome"],"to":dst,**p})
                children[model["states"][dst]["observation"]].add(dst)
        require(digest(step["proof"])==digest(proofs),"missing, altered or reordered required outcome proof")
        branches={o:key(ss) for o,ss in children.items()}
        require(digest(step["branches"])==digest(branches),"incorrect observation update or omitted branch")
        for ss in children.values():
            nxt=key(ss)
            require(nxt in nodes and type(nodes[nxt]) is dict and type(nodes[nxt].get("rank")) is int and
                    nodes[nxt]["rank"]<step["rank"],"progress fails at "+nxt)
            todo.append(tuple(sorted(ss)))
    require(visited==nodes.keys(),"unreachable certificate nodes")
    require(choice_count<=model["limits"]["choices"],"policy exceeds choice budget")
    return {"accepted":True,"result":"ACCEPTED","nodes":len(visited),"choices":choice_count,"scope":SCOPE}
