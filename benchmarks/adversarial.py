"""Compare the production solver to truth tables and exercise intentionally defective copies."""
import copy
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.challenges import analyze, load_model, verify_certificate
from engine.challenges.model import validate_model
from engine.challenges.planner import _analyze
from engine.scenario import parse_json

SOURCE = "engine/challenges/planner.py"
MUTANTS = {
    "unknown-as-success": ('("UNKNOWN" in verdicts and not optimistic)', 'False'),
    "ignore-negative-contract": ('"FAIL" in verdicts or ', ''),
    "collapse-hidden-histories": ('tuple(sorted(members)) for label,members', 'tuple(sorted(members)[:1]) for label,members'),
    "ignore-intervention-precondition": ('not set(action["requires"])<=enabled', 'False'),
    "omit-secondary-outcomes": ('for edge in action["from"][s]:', 'for edge in action["from"][s][:1]:'),
}


def tables():
    model = load_model(ROOT/"challenges/counter.json")
    for action in ("retry","skip"):
        for hidden,seen in (("before","seen_absent"),("after","seen_applied")):
            for source in (hidden,seen):
                model["actions"][action]["from"][source] = [
                    {"to":"one","outcome":"return","check":source+"."+action}]
    validate_model(model)
    mismatches = []
    count = 0
    for values in itertools.product(("PASS","FAIL","UNKNOWN"),repeat=4):
        verdicts = dict(zip(itertools.product(("before","after"),("retry","skip")),values))
        probes = {v:{"verdict":"PASS","lines":[1]} for v in model["initial"].values()}
        for edges in model["actions"].values():
            for source,outcomes in edges["from"].items():
                for edge in outcomes:
                    check = edge["check"]
                    hidden = {"seen_absent":"before","seen_applied":"after"}.get(source,source)
                    contract = verdicts.get((hidden,check.split(".")[-1]),"PASS")
                    probes[check] = {"verdict":contract,"lines":[1]}
        for different,inspect in itertools.product((False,True),repeat=2):
            # Enumerate executable policies without using the solver or its graph operations.
            # Rows are decision tables mapping the histories to a pair of recovery actions.
            strategies = itertools.product(("retry","skip"),repeat=2)
            possible = [(a,b) for a,b in strategies if different or inspect or a==b]
            def succeeds(allow):
                return any(verdicts["before",a] in allow and verdicts["after",b] in allow for a,b in possible)
            expected = "PASS" if succeeds({"PASS"}) else "INCONCLUSIVE" if succeeds({"PASS","UNKNOWN"}) else "FAIL"
            ctx = {"visible":{"before":"lost","after":"lost2" if different else "lost"}, "probes":probes,
                   "experiment":"truth-table","classification":"synthetic_fixture"}
            actual = _analyze(model,ctx,{"inspect"} if inspect else set())["verdict"]
            count += 1
            if actual != expected:
                mismatches.append([values,different,inspect,actual,expected])
    return {"evaluated":count,"mismatches":len(mismatches),"first_difference":next(iter(mismatches),None)}


def regressions():
    # Load held-out measurement failures into the same mailbox topology.
    from engine.challenges.evidence import context
    m = load_model(ROOT/"challenges/mailbox.json")
    ctx = context(m,ROOT/"challenges/fixtures/mailbox")
    ctx["probes"]["publish.offline"]["verdict"]="FAIL"
    adverse = _analyze(m,ctx,set())["verdict"]
    base = analyze(load_model(ROOT/"challenges/counter.json"),ROOT/"evidence/challenges/qnx-counter")["verdict"]
    res = tables()
    return {"oracle_mismatches":res["mismatches"],"failed_mailbox_branch":adverse,"native_blind_recovery":base}


def attacks():
    m = load_model(ROOT/"challenges/counter.json")
    data = ROOT/"evidence/challenges/qnx-counter"
    original = parse_json((ROOT/"evidence/certificates/counter-diagnosis.json").read_bytes())
    verify_certificate(m,data,original)
    results = []
    for name in ("omit-outcome","unknown-contract","persistent-identity","collapse-histories",
                 "lost-reply-means-zero","unknown-action","no-progress","other-acquisition","artifact-digest",
                 "omit-diagnosis","incorrect-terminal","unsupported-intervention"):
        c = copy.deepcopy(original)
        root = c["nodes"]["after+before"]
        source = data
        if name=="omit-outcome": root["proof"].pop()
        elif name=="unknown-contract": root["proof"][0]["verdict"]="UNKNOWN"
        elif name=="persistent-identity": root["identities"]["before"]=root["identities"]["after"]
        elif name=="collapse-histories": root["members"]=["before"]
        elif name=="lost-reply-means-zero": c["initial"][next(iter(c["initial"]))]=["before"]
        elif name=="unknown-action": root["action"]="invented"
        elif name=="no-progress": c["nodes"]["seen_applied"]["rank"]=root["rank"]
        elif name=="other-acquisition": source=ROOT/"evidence/challenges/qnx-counter-repeat"
        elif name=="artifact-digest": c["binary_sha256"]["counter-lab"]="0"*64
        elif name=="omit-diagnosis": root["branches"].pop("applied")
        elif name=="incorrect-terminal": root.update(action=None,rank=0,branches={},proof=[])
        elif name=="unsupported-intervention": c["enabled"]=[]
        try:
            verify_certificate(m,source,c)
            result,reason = "ACCEPTED",""
        except ValueError as exc:
            result,reason = "REJECTED",str(exc)
        results.append({"id":name,"result":result,"diagnostic":reason})
    return results


def run():
    baseline = regressions()
    expected = {"oracle_mismatches":0,"failed_mailbox_branch":"FAIL","native_blind_recovery":"FAIL"}
    if baseline != expected:
        raise AssertionError(baseline)
    outcomes = []
    for name,(old,new) in MUTANTS.items():
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            shutil.copytree(ROOT/"engine",work/"engine",ignore=shutil.ignore_patterns("__pycache__"))
            for path in ("challenges","evidence","benchmarks"):
                (work/path).mkdir() if path=="benchmarks" else (work/path).symlink_to(ROOT/path,target_is_directory=True)
            shutil.copy(__file__,work/"benchmarks/adversarial.py")
            target = work/SOURCE
            code = target.read_text()
            if code.count(old)!=1:
                raise ValueError("mutant source drift: "+name)
            target.write_text(code.replace(old,new))
            cmd = [sys.executable,"-B","benchmarks/adversarial.py","--probe"]
            proc = subprocess.run(cmd,cwd=work,capture_output=True,text=True,check=True)
            observed = json.loads(proc.stdout)
            outcomes.append({"id":name,"changed_source":SOURCE,"result":"detected" if observed!=baseline else "survived",
                             "observed":observed})
    return {"oracle":tables(),"baseline":baseline,"planner_code_mutations":outcomes,
            "malformed_or_unrelated_certificates":attacks(),
            "scope":"Four action contracts, two histories, two observation partitions, with or without a conclusive diagnostic. 3^4 × 2 × 2 truth tables. The mailbox regression additionally exercises a required environmental branch. Production mutations run as separate Python processes using disposable source copies."}


if __name__=="__main__":
    print(json.dumps(regressions() if sys.argv[1:]==["--probe"] else run(),indent=2))
