"""Finite recovery challenges with partial observations and evidence-backed certificates."""
from ..scenario import digest, require
from .model import load_model, validate_model, enabled_set
from .evidence import context
from .planner import analyze, synthesize
from .checker import header, verify_certificate


def certify(model,bundle,enabled=()):
    report=analyze(model,bundle,enabled)
    require(report["verdict"]=="PASS","a verified recovery policy is required for certification")
    nodes={k:{**v,"identities":{s:digest(model["states"][s]) for s in v["members"]}} for k,v in report["policy"].items()}
    certificate={**header(model,context(model,bundle),enabled_set(model,enabled)),
                 "initial":report["initial_belief"],"initial_proofs":report["initial_checks"],"nodes":nodes}
    verify_certificate(model,bundle,certificate)
    return certificate
