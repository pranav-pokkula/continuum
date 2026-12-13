"""Produce a portable, evidence-bound, independently checked release gate."""
import argparse
from html import escape
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from . import release_certificate
from .challenges import analyze, certify, synthesize, validate_model, verify_certificate
from .registry import admitted
from .evidence import read_bundle, _snapshot
from .planner import plan
from .scenario import digest, parse_json, require, validate_scenario

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "scenarios/examples/industrial.json"
DEFAULT_BUNDLE = ROOT / "evidence/samples/qnx-industrial"
DEFAULT_CERTIFICATE = ROOT / "evidence/certificates/industrial.json"
CODES = {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}
SCOPE = "Applies only to the declared model, artifacts, assumptions and measured outcomes. Hashes detect content changes relative to the supplied manifest. They do not authenticate the observer or establish hardware safety, regulatory certification or complete fault coverage."


def _json_file(path, limit=2_000_000):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= limit, f"missing or oversized file: {path.name}")
    return parse_json(path.read_bytes())


def _bundle_record(folder):
    empty = {"origin":"unavailable","mode":"recorded_evidence_verification","id":None,
             "complete":False,"events":[],"manifest_sha256":None,"files":{},"environment":{},
             "binary_sha256":{},"source_files":{},"reproduce":None}
    if folder is None:
        return empty, None
    directory = Path(folder)
    # Missing dependencies produce INCONCLUSIVE. Invalid present evidence is an input error.
    if not directory.exists():
        return empty, None
    meta, rows = read_bundle(directory)
    manifest = _json_file(directory/"manifest.json")
    receipt = _json_file(directory/"build.json") if "build.json" in manifest["files"] else {}
    sources = receipt.get("native_source_sha256",receipt.get("source_sha256",{}))
    if sources:
        require(type(sources) is dict and all(isinstance(k,str) and isinstance(v,str) and len(v)==64
                and all(c in "0123456789abcdef" for c in v) for k,v in sources.items()), "invalid source hash map")
    return {**empty,"origin":meta["classification"],"id":meta["id"],"complete":meta["complete"],
            "events":rows,"manifest_sha256":digest(manifest),"files":manifest["files"],"environment":meta["environment"],
            "binary_sha256":meta["binary_sha256"],"source_files":sources,"reproduce":meta["reproduce"]}, directory


def _certificate(kind,model,folder,enabled,verdict,supplied):
    result={"status":"unavailable","sha256":None,"artifact":None,"check":None}
    if supplied is not None:
        cert=_json_file(supplied,4_000_000)
    elif verdict == "PASS":
        cert=release_certificate.issue(model,folder) if kind=="release" else certify(model,folder,enabled)
    else:
        return result
    require(folder is not None,"cannot verify supplied certificate without the original bundle")
    if kind=="release":
        checked=release_certificate.verify(model,folder,cert)
    else:
        require(type(cert) is dict and cert.get("enabled")==sorted(enabled),"certificate selects different interventions")
        checked=verify_certificate(model,folder,cert)
    require(verdict=="PASS","certificate and computed recovery verdict disagree")
    return {"status":"accepted","sha256":digest(cert),"artifact":cert,"check":checked}


def _release(model,folder):
    report=plan(model,folder)
    coverage=report["coverage"]
    states={n:{"versions":s["versions"],"persistent":s["persistent"],"state_sha256":s["identity"],
               "persistent_sha256":digest(s["persistent"])} for n,s in report["states"].items()}
    findings=report["counterexamples"]
    verified=[]
    if report["normal_sequence"]:
        verified.append("Normal route: "+" → ".join(report["normal_sequence"]))
    if coverage["evidenced_edges"]:
        verified.append(f"{coverage['evidenced_edges']} of {coverage['total_edges']} declared outcome edges have conclusive observations.")
    unknown=[e["check"] for e in report["edges"] if e["verdict"]=="UNKNOWN"]
    unresolved=[f"Missing or inconclusive edge: {check}" for check in unknown]
    unresolved.extend(f"Unexplored declared state: {s}" for s in coverage["unexplored_states"])
    if report["verdict"]!="PASS":
        unresolved.extend(msg for msg in report["blockers"] if msg not in unresolved)
    recovery={"policy":report["policy"],"sequence":report["normal_sequence"],"coverage":coverage,"findings":findings,
              "blind_spot":None,"interventions":[],"rejected_actions":report["rejected_actions"]}
    detail={"states":states,"initial":model["initial"],"desired":model["desired"],"approved_recovery":model["approved_recovery"],
            "components":model["services"],"fault_budget":model["states"][model["initial"]]["fault_budget"]}
    return report["verdict"],recovery,detail,verified,unresolved


def _challenge(model,folder,enabled):
    report=analyze(model,folder,enabled)
    baseline=analyze(model,folder,()) if enabled else report
    options=synthesize(model,folder)
    verified=[]
    for state,obs in sorted(report["initial_checks"].items()):
        if obs["verdict"]=="PASS":
            verified.append(f"Observed initial history {state} ({obs['check']}).")
    unknown=[f"Missing or inconclusive check: {k}" for k in report["coverage"]["unknown_checks"]]
    if not report["coverage"]["search_complete"]:
        unknown.append("The belief exploration budget was reached.")
    if report["verdict"]=="FAIL":
        unknown.append("No finite verified policy satisfies every declared observation branch with the selected interventions.")
    recovery={"policy":report["policy"],"sequence":[],"coverage":report["coverage"],"findings":baseline["witness"],
              "blind_spot":{"detected":baseline["blind_spot"],"witness":baseline["witness"],"status":baseline["status"]},
              "interventions":options["candidates"],"enabled":sorted(enabled),"used":report["used_interventions"],
              "minimum_cost":options["minimum_cost"],"recovery_status":report["status"]}
    states={n:{"versions":s["versions"],"persistent":s["persistent"],"state_sha256":digest(s),
               "persistent_sha256":digest(s["persistent"])} for n,s in model["states"].items()}
    detail={"states":states,"initial":report["initial_belief"],"desired":model["goal"],"approved_recovery":[],
            "components":model["components"],"fault_budget":model["fault_budget"]}
    return report["verdict"],recovery,detail,verified,unknown


def build_passport(model_path=DEFAULT_MODEL,bundle_path=None,*,certificate_path=None,enabled=(),source_revision=None,require_native=False):
    return _gate(model_path, bundle_path, certificate_path=certificate_path, enabled=enabled,
                 source_revision=source_revision, require_native=require_native)


def _gate(model_path, bundle_path, *, certificate_path=None, enabled=(), source_revision=None,
          require_native=True, acquired_manifest=None):
    kwargs = dict(certificate_path=certificate_path, enabled=enabled, source_revision=source_revision,
                  require_native=require_native, acquired_manifest=acquired_manifest)
    if require_native and bundle_path is not None and Path(bundle_path).exists():
        # Evaluate one byte snapshot through the planner, issuer, verifier and provenance gate.
        with tempfile.TemporaryDirectory() as tmp:
            for name, data in _snapshot(bundle_path).items():
                (Path(tmp) / name).write_bytes(data)
            return _build(model_path, Path(tmp), **kwargs)
    return _build(model_path, bundle_path, **kwargs)


def _build(model_path, bundle_path, *, certificate_path, enabled, source_revision, require_native, acquired_manifest):
    """Deterministic model-scoped gate. Raises ValueError/OSError for invalid artifacts."""
    model=_json_file(model_path)
    require(type(model) is dict,"expected release or challenge definition")
    evidence,folder=_bundle_record(bundle_path)
    if "interventions" in model:
        kind="challenge"
        validate_model(model)
        verdict,recovery,detail,verified,unresolved=_challenge(model,folder,enabled)
    else:
        kind="release"
        validate_scenario(model)
        require(not enabled,"intervention selection requires a challenge model")
        verdict,recovery,detail,verified,unresolved=_release(model,folder)
    if acquired_manifest is not None:
        evidence["mode"] = "fresh_native_acquisition"
    certificate=_certificate(kind,model,folder,enabled,verdict,certificate_path)
    if folder is None:
        unresolved.insert(0,"No evidence bundle is available.")
    elif not evidence["complete"]:
        unresolved.insert(0,"The acquisition was incomplete.")
    if require_native and verdict == "PASS" and (
        evidence["origin"] not in {"actual_native_qnx", "recorded_native"} or
        not (admitted(digest(model), evidence["manifest_sha256"]) or
             acquired_manifest is not None and acquired_manifest == evidence["manifest_sha256"])):
        verdict = "INCONCLUSIVE"
        unresolved.append("The gate requires a reviewed or directly acquired native QNX manifest for this model.")
    limitations=[SCOPE,*model["assumptions"]]
    if evidence["origin"]=="synthetic_fixture":
        limitations.append("This policy was evaluated using authored fixture observations.")
    if source_revision is not None:
        require(type(source_revision) is str and 1<=len(source_revision)<=128 and all(ch.isalnum() or ch in "-_." for ch in source_revision),
                "source revision must be a short revision identifier")
    revision={"declared":source_revision,"recorded_source_tree_sha256":digest(evidence["source_files"]) if evidence["source_files"] else None,
              "basis":"recorded build input hashes" if evidence["source_files"] else "source hashes unavailable"}
    result={"schema_version":"continuum.release-passport.v1","kind":kind,"release_id":model["id"],"model_sha256":digest(model),
            "title":model.get("title",model["id"]),"source_revision":revision,
            "verdict":verdict,"approved":verdict=="PASS" and certificate["status"]=="accepted",
            "model":model,"configuration":detail,"evidence":evidence,"recovery":recovery,"certificate":certificate,
            "conditions":{"verified":verified,"unresolved":unresolved,"limitations":limitations}}
    result["passport_id"]="sha256:"+digest(result)
    return result


def _text(value):
    return escape(str(value),quote=True)


def _json_block(value):
    return "<pre>"+escape(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False))+"</pre>"


def _list(items,empty):
    return "<ul>"+"".join("<li>"+_text(x)+"</li>" for x in items)+"</ul>" if items else "<p>"+_text(empty)+"</p>"


def render_html(p):
    """Self-contained, script-free report. Imported text is always escaped."""
    verdict=p["verdict"]
    evidence=p["evidence"]
    cert=p["certificate"]
    rec=p["recovery"]
    c=p["conditions"]
    native=evidence["environment"].get("target",evidence["origin"])
    status_color={"PASS":"#146247","FAIL":"#a73030","INCONCLUSIVE":"#856118"}[verdict]
    rows=[]
    for i,row in enumerate(evidence["events"],1):
        rows.append(f'<tr><td>{i}</td><td>{_text(row.get("check",""))}</td><td>{_text(row.get("verdict",""))}</td><td>{_text(row.get("observed",""))}</td></tr>')
    policy="".join(f'<li><strong>{_text(n)}</strong> · {_text(step["action"] or "goal")}<br><small>{_text(step["branches"])}</small></li>' for n,step in rec["policy"].items())
    return f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Release Passport · {_text(p["title"])}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;color:#203138;background:#f0f1eb;font:16px/1.5 system-ui,sans-serif}}
header,main,footer{{max-width:950px;margin:auto;padding:24px}}header{{border-bottom:2px solid #203138;display:flex;justify-content:space-between;align-items:baseline;gap:12px}}
header b{{letter-spacing:.12em}}main{{background:#fff}}h1{{font-size:clamp(2rem,5vw,4rem);line-height:1;letter-spacing:-.04em;margin:.4em 0}}
h2{{font-size:1.35rem;margin-top:1.6em}}h3{{margin-bottom:.3em}}.verdict{{color:{status_color};font-size:1.4rem;font-weight:bold}}
a{{color:#20575c}}code,pre,td:nth-child(2){{font-family:ui-monospace,monospace}}code,small{{overflow-wrap:anywhere}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f4f0;padding:1rem;font-size:.85rem}}
section{{border-top:1px solid #b4bbb6;margin-top:1.6rem}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:1.2rem}}
table{{width:100%;border-collapse:collapse;font-size:.9rem}}td,th{{text-align:left;padding:.45rem;border-bottom:1px solid #d7dad4;overflow-wrap:anywhere}}
summary{{padding:.6rem 0;cursor:pointer;font-weight:650}}li{{margin:.4rem 0}}.scroll{{overflow:auto}}@media print{{body,main{{background:white}}}}
</style><header><b>CONTINUUM</b><span>Release Passport · v1</span></header><main>
<p class="verdict">{_text(verdict)}</p><h1>{_text(p["title"])}</h1>
<p>{_text(p["kind"].capitalize())} model · {_text(native)} · {_text(evidence['mode'].replace('_',' '))}</p>
<div class="grid"><div><h3>Experiment</h3><small>{_text(evidence["id"] or "Unavailable")}</small></div><div><h3>Certificate</h3>{_text(cert["status"].capitalize())}</div><div><h3>Evidence</h3>{len(rows)} observations · {_text(evidence["origin"])}</div></div>
<section><h2>Release decision</h2><h3>Verified conditions</h3>{_list(c["verified"],"No conditions verified.")}<h3>Unresolved conditions</h3>{_list(c["unresolved"],"No unresolved conditions for the selected policy within this model.")}</section>
<section><h2>Recovery policy</h2><ul>{policy}</ul><details><summary>Failure findings and interventions</summary>{_json_block({"findings":rec["findings"],"interventions":rec["interventions"]})}</details></section>
<section><h2>Evidence</h2><p><a href="passport.json">Download the machine-readable passport</a></p>
<details><summary>Inspect {len(rows)} recorded observations</summary><div class="scroll"><table><thead><tr><th>Line</th><th>Check</th><th>Verdict</th><th>Observed</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></details>
<details><summary>Artifact and source identities</summary>{_json_block({"passport":p["passport_id"],"model":p["model_sha256"],"source":p["source_revision"],"manifest":evidence["manifest_sha256"],"files":evidence["files"],"binaries":evidence["binary_sha256"],"certificate":cert["sha256"]})}</details>
<details><summary>Independent certificate result</summary>{_json_block(cert["check"])}</details></section>
<section><h2>Assumptions and limitations</h2>{_list(c["limitations"],"")}</section></main><footer><code>{_text(p["passport_id"])}</code></footer></html>
'''


def export(p, destination):
    """Publish the two-file directory together; repeated identical exports are idempotent."""
    out=Path(destination)
    contents={"index.html":render_html(p).encode(),"passport.json":(json.dumps(p,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()}
    if out.exists():
        if not out.is_symlink() and out.is_dir() and {x.name for x in out.iterdir()}==contents.keys() and all(
            not (out/n).is_symlink() and (out/n).is_file() and (out/n).read_bytes()==b for n,b in contents.items()):
            return
        raise ValueError("output already exists with different content; choose a new directory")
    out.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix=".passport-",dir=out.parent))
    try:
        for name,data in contents.items():
            (temp/name).write_bytes(data)
        os.rename(temp,out)
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model",nargs="?",type=Path)
    parser.add_argument("--bundle",type=Path)
    parser.add_argument("--certificate",type=Path)
    parser.add_argument("--enable",action="append",default=[])
    parser.add_argument("--source-revision",help="optional caller-declared release revision")
    parser.add_argument("--output",type=Path,help="directory for index.html and passport.json")
    parser.add_argument("--require-native", action="store_true", help="require native QNX evidence for approval")
    parser.add_argument("--json",action="store_true",help="emit the complete machine-readable passport")
    args=parser.parse_args(argv)
    demo=args.model is None and args.bundle is None
    try:
        p=build_passport(args.model or DEFAULT_MODEL,DEFAULT_BUNDLE if demo else args.bundle,
                         certificate_path=args.certificate or (DEFAULT_CERTIFICATE if demo else None),
                         enabled=args.enable,source_revision=args.source_revision,require_native=args.require_native)
        if args.output:
            export(p,args.output)
        if args.json:
            print(json.dumps(p,indent=2,sort_keys=True))
        else:
            print(f"{p['verdict']}  {p['release_id']}  recorded evidence ({p['evidence']['origin']})")
            print(f"Certificate: {p['certificate']['status']}   {p['passport_id']}")
            if args.output:
                print(args.output/"index.html")
        return CODES[p["verdict"]]
    except (OSError,ValueError,RecursionError) as e:
        print(json.dumps({"approved":False,"status":"INPUT_ERROR","error":str(e)}),file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
