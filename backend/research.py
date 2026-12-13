"""Read the recorded counter experiment and check exported observation policies."""
import copy
import hashlib
from pathlib import Path

from engine.challenges import analyze, load_model, synthesize, verify_certificate
from engine.evidence import read_bundle
from engine.scenario import parse_json

ROOT = Path(__file__).resolve().parents[1]
COUNTER = ROOT / "challenges/counter.json"
EVIDENCE = ROOT / "evidence/challenges/qnx-counter"
OPTIONS = {"base": (), "diagnosis": ("inspect",), "receipt": ("receipt",)}


def stored_certificate(mode):
    return parse_json((ROOT / "evidence/certificates" / f"counter-{mode}.json").read_bytes())


def check(mode, sample, certificate=None):
    if mode not in ("diagnosis", "receipt") or sample not in ("original", "damaged"):
        raise ValueError("Choose a supported intervention and certificate sample")
    model = load_model(COUNTER)
    candidate = copy.deepcopy(certificate) if certificate is not None else stored_certificate(mode)
    if not isinstance(candidate, dict) or candidate.get("enabled") != list(OPTIONS[mode]):
        return {"result": "REJECTED", "detail": "Certificate intervention differs from the selected policy"}
    if sample == "damaged":
        verify_certificate(model, EVIDENCE, candidate)
        step = next(node for node in candidate["nodes"].values() if node["branches"])
        del step["branches"][next(iter(step["branches"]))]
    try:
        verify_certificate(model, EVIDENCE, candidate)
    except ValueError as error:
        return {"result": "REJECTED", "detail": str(error)}
    return {"result": "ACCEPTED", "detail": f'Checked {len(candidate["nodes"])} policy nodes against the model and sealed QNX acquisition.'}


def counter():
    model = load_model(COUNTER)
    meta, trials = read_bundle(EVIDENCE)
    runs = synthesize(model, EVIDENCE)
    modes = []
    for mode, enabled in OPTIONS.items():
        report = analyze(model, EVIDENCE, enabled)
        resource = model["interventions"][enabled[0]] if enabled else None
        item = {"id": mode, "name": {"base":"Blind recovery", "diagnosis":"Inspect the counter",
                                     "receipt":"Replay with receipt"}[mode],
                "verdict": report["verdict"], "cost": resource["cost"] if resource else 0,
                "explanation": (" ".join(resource[k] for k in ("semantics", "precondition", "effect")) if resource
                                else "Retry can add a second effect. Skip can leave the first effect missing."),
                "policy": [f'{", ".join(s["members"])} → {s["action"]}' for s in report["policy"].values()
                           if s["action"] is not None]}
        if report["verdict"] == "PASS" and resource:
            cert = stored_certificate(mode)
            item["certificate"] = cert
            item["checks"] = {kind: check(mode, kind, cert) for kind in ("original", "damaged")}
        modes.append(item)
    return {"native":{"target":meta["environment"]["target"], "trials": trials,
                      "shared":len({(r["client_rc"],r["client_errno"],r["restarted"]) for r in trials}) == 1,
                      "sha256":hashlib.sha256((EVIDENCE / "manifest.json").read_bytes()).hexdigest()},
            "modes":modes, "scope":runs["scope"],
            "search":f'Compared {runs["tested_sets"]} of {runs["total_sets"]} declared intervention sets. Minimum sufficient cost: {runs["minimum_cost"]} catalog units.',
            "checker":"python3 -m engine.challenges verify challenges/counter.json --bundle evidence/challenges/qnx-counter --certificate counter-{mode}-certificate.json"}
