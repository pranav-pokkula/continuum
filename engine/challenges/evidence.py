"""Observation applicability and provenance, shared by issuer and independent verifier."""
from pathlib import Path
from . import git_pick, industrial_pair
from ..evidence import read_bundle
from ..scenario import digest, parse_json, require

COUNTER = "f90e2619ac8f4ed4900d885808394b280fe8594561d7c222597d7844bf2e0cf2"
PROTOCOL = "a2e0cf810e4171fa67a800210911adb047ea5ac320723d96e70f3dc774a79696"


def native_counter(rows):
    probes={}
    visible={"before":set(),"after":set()}
    starts={"before":[],"after":[]}
    seen=set()
    for i,row in enumerate(rows,1):
        h,a=row.get("boundary"),row.get("action")
        require(h in ("before","after") and a in ("retry","skip","diagnose","receipt"),"unknown counter case")
        check=f"{h}.{a}"
        require(check not in seen and row["check"]==check,"duplicate or mislabeled native observation")
        seen.add(check)
        ints=("hidden_count","final_count","initial_count","old_pid","new_pid","op_id","client_rc","client_errno",
              "duplicate_count","hidden_receipt_id","final_receipt_id","diagnostic_count","exit_status")
        require(all(type(row.get(k)) is int for k in ints),"missing integral counter measurement")
        hidden,final=row["hidden_count"],row["final_count"]
        require(row["initial_count"]==0 and hidden==int(h=="after") and row["op_id"]==4107,"wrong operation history")
        require(row["client_rc"]==-1 and row["client_errno"]>0 and row["acknowledged"] is False and
                row["restarted"] is True and min(row["old_pid"],row["new_pid"])>0 and row["old_pid"]!=row["new_pid"] and
                row["exit_status"]==75,"missing interrupted IPC and restarted process")
        receipt=(a=="receipt")
        retried=(a in ("retry","receipt") or (a=="diagnose" and hidden==0))
        require(row["receipt_enabled"] is receipt and row["attempt_ids"]==([4107,4107] if retried else [4107]),"unexpected intervention or replay ID")
        require(row["hidden_receipt_id"]==(4107 if receipt and hidden else 0) and
                row["final_receipt_id"]==(4107 if receipt else 0) and row["deduplicated"] is (receipt and bool(hidden)),
                "receipt precondition, persisted identifier or deduplication mismatch")
        diag=("applied" if hidden else "absent") if a=="diagnose" else "none"
        require(row["diagnostic"]==diag and row["diagnostic_count"]==(hidden if a=="diagnose" else -1),"diagnostic observation disagrees with hidden state")
        expected_count={"retry":hidden+1,"skip":hidden,"diagnose":1,"receipt":1}[a]
        require(final==expected_count,"observed destination differs from modeled persisted count")
        outcome="exactly_once" if final==1 else "missing_effect" if final==0 else "duplicate_effect"
        require(0<=final<=2 and row["observed"]==outcome and row["duplicate_count"]==max(0,final-1) and
                row["verdict"]==("PASS" if final==1 else "FAIL"),"terminal counter evidence inconsistent")
        visible[h].add(f"ipc={row['client_rc']},errno={row['client_errno']},restarted=true")
        starts[h].append(i)
        if a=="diagnose":
            probes[check+".observe"]={"verdict":"PASS","lines":[i]}
            probes[check+".finish"]={"verdict":row["verdict"],"lines":[i]}
        else:
            probes[check]={"verdict":row["verdict"],"lines":[i]}
    require(seen=={f"{h}.{a}" for h in starts for a in ("retry","skip","receipt","diagnose")},"complete native acquisition requires all eight raw cases")
    for h in starts:
        if starts[h]:
            probes[h+".initial"]={"verdict":"PASS","lines":starts[h]}
    # Different errno values between histories legitimately split the initial belief.
    # Variation within one hidden state exceeds this deterministic observation model.
    require(all(len(v)<=1 for v in visible.values()),"observation varies within a single native history")
    return probes,{h:next(iter(v)) for h,v in visible.items() if v}


CATALOG = "974816b7127c87f61cda91fbdd97969050f15bff5ddaa203044278690d4cc62f"


def catalog_probes(rows):
    expected = {"split.stopped": "empty", "atomic.stopped": "1=pump,2=valve",
                "split.rebuilt": "1=PUMP,2=VALVE", "atomic.rebuilt": "1=PUMP,2=VALVE"}
    probes = {}
    for line, row in enumerate(rows, 1):
        name = row.get("check")
        require(name in expected and name not in probes, "unexpected or duplicate catalog observation")
        passed = row.get("items") == "1=pump=30,2=valve=12" and row.get("observed") == expected[name]
        verdict = "PASS" if passed else "FAIL"
        require(row.get("verdict") == verdict, "inconsistent catalog contract")
        probes[name] = {"verdict": verdict, "lines": [line]}
    require(probes.keys() == expected.keys(), "missing catalog outcome")
    return probes


def context(model, bundle):
    visible={s:model["states"][s]["observation"] for s in model["initial"]}
    if bundle is None:
        return {"classification":"unavailable","complete":False,"experiment":None,"binary_sha256":{},
                "manifest_sha256":None,"evidence_sha256":None,"visible":visible,"probes":{}}
    folder=Path(bundle)
    meta,rows=read_bundle(folder)
    native=meta["classification"] in {"actual_native_qnx","recorded_native"}
    catalog = native and digest(model) == CATALOG
    git = native and digest(model) == git_pick.MODEL
    paired = native and digest(model) == "97c3f42bb01aab4ce2a19e5272133effb4eef76c94f1cf4a78adff24693c2d1d"
    if paired:
        require(meta["scenario"] == "industrial-pair" and meta["scenario_sha256"] == digest(model),
                "industrial paired-history model mismatch")
        require(digest(parse_json((folder / "build.json").read_bytes())) == "bce1e78c128f8794ffac5d841d997958fee89abfe6e7e5a21d5d8d876f11eae2",
                "industrial source, command or executable mismatch")
    elif git:
        require(meta["scenario"] == "git-pick" and meta["scenario_sha256"] == git_pick.MODEL
                and meta["binary_sha256"] == {"git": git_pick.BINARY}, "Git scenario or executable mismatch")
        build = parse_json((folder/"build.json").read_bytes())
        require(build.get("source_sha256") == {"integrations/git-pick/run.sh": git_pick.SCRIPT}, "Git protocol changed")
    elif catalog:
        require(meta["scenario_sha256"] == CATALOG and meta["scenario"] == "sqlite-catalog",
                "unrelated SQLite experiment")
        require(set(meta["binary_sha256"]) == {"sqlite3"}, "missing SQLite executable identity")
        raw = (folder / "sqlite.stdout").read_bytes().splitlines()
        warning = b"WARNING: attempt to configure SQLite after initialization."
        require([line for line in raw if line != warning] == (folder / "events.jsonl").read_bytes().splitlines(),
                "indexed catalog observations disagree with the SQLite transcript")
        build = parse_json((folder/"build.json").read_bytes())
        require(build.get("source_sha256") == {"native/sqlite_catalog/run.sh":
                "3c706537c31454aecb29db26a93ac656525d820eb3f6c13a4845a3c5bcd12b18"}, "unregistered SQLite experiment script")
    elif native:
        require(digest(model)==COUNTER and (meta["scenario"],meta["scenario_sha256"])==("counter-ack-loss",PROTOCOL),
                "native evidence does not bind this workload model and protocol")
        require(set(meta["binary_sha256"])=={"counter-lab"},"missing counter-lab artifact identity")
    else:
        require(meta["scenario"]==model["id"] and meta["scenario_sha256"]==digest(model),"unrelated evidence or model fingerprint")
    probes={}
    complete=meta["complete"] and meta["classification"]!="unavailable"
    if complete and paired:
        probes, observations = industrial_pair.observations(rows)
        visible.update(observations)
    elif complete and git:
        probes = git_pick.observations(rows)
    elif complete and catalog:
        probes = catalog_probes(rows)
    elif complete and native:
        probes, observations=native_counter(rows)
        visible.update(observations)
    elif complete:
        for i,row in enumerate(rows,1):
            if "check" in row:
                check=row["check"]
                require(check not in probes,"duplicate challenge observation")
                probes[check]={"verdict":row["verdict"],"lines":[i]}
    return {"classification":meta["classification"],"complete":complete,"experiment":meta["id"],"binary_sha256":meta["binary_sha256"],
            "manifest_sha256":digest(parse_json((folder/"manifest.json").read_bytes())),"evidence_sha256":digest([meta,rows]),
            "visible":visible,"probes":probes}


def observation(ctx, check):
    return {"check":check,**ctx["probes"].get(check,{"verdict":"UNKNOWN","lines":[]})}
