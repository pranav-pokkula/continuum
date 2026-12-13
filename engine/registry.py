"""Only the trusted installation supplies adapter records and acquisition pins."""
from pathlib import Path
from .scenario import parse_json

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = parse_json((ROOT / "engine/registered.json").read_bytes())


def admitted(model_hash, manifest_hash):
    return any(entry["model_sha256"] == model_hash and manifest_hash in entry["acquisitions"]
               for entry in ADAPTERS.values())
