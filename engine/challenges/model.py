"""Declarative finite recovery models. Inputs never supply executable operations."""
from pathlib import Path
from ..scenario import digest, fields, identifier, integer, mapping, member, parse_json, require, string, strings


def validate_model(m):
    fields(m,"format id components initial goal invariant fault_budget assumptions limits interventions states actions","challenge")
    integer(m["format"],"format",1,1)
    identifier(m["id"],"challenge.id")
    string(m["invariant"],"invariant")
    integer(m["fault_budget"],"fault_budget",0,16)
    strings(m["assumptions"],"assumptions")
    require(m["assumptions"],"at least one assumption required")
    fields(m["limits"],"beliefs choices intervention_sets","limits")
    for k, cap in (("beliefs",4096),("choices",8192),("intervention_sets",1024)):
        integer(m["limits"][k],k,1,cap)
    for key,cap in (("components",32),("initial",128),("states",128),("goal",32)):
        mapping(m[key],key,cap)
    for name,versions in m["components"].items():
        strings(versions,name,ids=True)
        require(versions,f"{name}: no versions")
    for k,v in m["goal"].items():
        string(v,k)
    identities=set()
    for name,state in m["states"].items():
        fields(state,"versions persistent observation invariant",name)
        require(type(state["versions"]) is dict and state["versions"].keys()==m["components"].keys(),f"{name}: missing component identities")
        for c,v in state["versions"].items():
            member(v,m["components"][c],c)
        mapping(state["persistent"],"persistent",64)
        require(m["goal"].keys()<=state["persistent"].keys(),f"{name}: goal fields missing")
        for v in state["persistent"].values():
            string(v,name)
        identifier(state["observation"],"observation")
        require(type(state["invariant"]) is bool,"state invariant must be boolean")
        identity=digest(state)
        require(identity not in identities,f"duplicate state identity: {name}")
        identities.add(identity)
    checks=set()
    for name,check in m["initial"].items():
        member(name,m["states"],"initial")
        identifier(check,"initial check")
        require(check not in checks,"initial evidence reused")
        checks.add(check)
    mapping(m["interventions"],"interventions",12,empty=True)
    for name,obj in m["interventions"].items():
        fields(obj,"kind cost semantics precondition effect applies",name)
        member(obj["kind"],{"information","behavior"},"kind")
        integer(obj["cost"],"cost",0,100000)
        for key in ("semantics","precondition","effect"):
            string(obj[key],key)
        strings(obj["applies"],"applies",ids=True)
        require(bool(obj["applies"]) and set(obj["applies"])<=m["states"].keys(),"invalid intervention applicability")
    mapping(m["actions"],"actions",128,empty=True)
    edges=0
    for operation, action in m["actions"].items():
        fields(action,"requires from",operation)
        strings(action["requires"],operation+".requires",ids=True)
        require(set(action["requires"])<=m["interventions"].keys(),"undeclared intervention")
        mapping(action["from"],"from",128)
        for source, outcomes in action["from"].items():
            member(source,m["states"],"action origin")
            require(all(source in m["interventions"][req]["applies"] for req in action["requires"]),f"{operation}: intervention inapplicable at {source}")
            require(type(outcomes) is list and 1<=len(outcomes)<=32,"expected one or more outcomes")
            seen=set()
            for e in outcomes:
                fields(e,"to check outcome","outcome")
                member(e["to"],m["states"],"destination")
                identifier(e["outcome"],"outcome")
                identifier(e["check"],"check")
                require(e["outcome"] not in seen,"duplicate environmental outcome")
                require(e["check"] not in checks,"each declared outcome requires a distinct observation key")
                seen.add(e["outcome"]);checks.add(e["check"])
                edges+=1
    require(edges<=8192,"too many underlying outcomes")
    return m


def load_model(path):
    p=Path(path)
    require(p.stat().st_size<=1_000_000,"challenge exceeds 1 MB")
    return validate_model(parse_json(p.read_bytes()))


def key(members):
    return "+".join(sorted(members))


def goal(model, members):
    return bool(members) and all(model["states"][s]["invariant"] and
        all(model["states"][s]["persistent"][k]==v for k,v in model["goal"].items()) for s in members)


def enabled_set(model, enabled):
    require(isinstance(enabled,(list,tuple,set,frozenset)),"enabled interventions must be a collection")
    require(all(type(x) is str for x in enabled) and len(set(enabled))==len(enabled),"invalid intervention selection")
    require(set(enabled)<=model["interventions"].keys(),"unsupported intervention")
    return set(enabled)
