"""Initialize, validate and evaluate a versioned Recovery Contract."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import passport
from .challenges.model import enabled_set, validate_model
from .registry import ADAPTERS, ROOT
from .scenario import digest, fields, parse_json, require, validate_scenario

VERSION = "continuum.recovery-contract.v1"


def validate(contract):
    fields(contract, "format application adapter model enabled", "contract")
    require(contract["format"] == VERSION, "unsupported contract version")
    adapter = contract["adapter"]
    require(type(adapter) is str and adapter in ADAPTERS, "unregistered adapter")
    entry = ADAPTERS[adapter]
    model = contract["model"]
    require(type(model) is dict and contract["application"] == model.get("id"), "application identity mismatch")
    if "interventions" in model:
        validate_model(model)
        enabled_set(model, contract["enabled"])
    else:
        validate_scenario(model)
        require(contract["enabled"] == [], "release adapter has no intervention selection")
    require(digest(model) == entry["model_sha256"], "model differs from registered adapter")
    return entry


def starter(adapter):
    entry = ADAPTERS[adapter]
    model = parse_json((ROOT / entry["model"]).read_bytes())
    contract = dict(format=VERSION, application=model["id"], adapter=adapter, model=model, enabled=entry["enable"])
    validate(contract)
    return contract


def checked_inputs(entry, folder):
    build = passport._json_file(folder / "build.json")
    require(digest(build) == entry["build_sha256"], "different native build or protocol receipt")
    for name, expected in build.get("native_source_sha256", build.get("source_sha256", {})).items():
        base = ROOT / "native/ambiguity" if entry["model"] == "challenges/counter.json" else ROOT
        require(hashlib.sha256((base / name).read_bytes()).hexdigest() == expected,
                f"checked-out experiment input differs: {name}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create an integration starter without overwriting a file")
    init.add_argument("--adapter", choices=sorted(ADAPTERS), default="industrial-v1")
    for name in ("validate", "gate", "rehearse"):
        cmd = commands.add_parser(name)
        if name != "validate":
            cmd.add_argument("--output", required=True, type=Path, help="new Release Passport directory")
        if name == "gate":
            cmd.add_argument("--bundle", type=Path, help="override the registered recorded acquisition")
            cmd.add_argument("--certificate", type=Path, help="independently check this policy")
        if name == "rehearse":
            cmd.add_argument("--evidence", required=True, type=Path, help="new directory for fresh QNX evidence")
    for cmd in commands.choices.values():
        cmd.add_argument("contract", nargs="?", type=Path, default=Path("recovery.contract.json"))
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            with args.contract.open("x") as f:
                json.dump(starter(args.adapter), f, indent=2)
                f.write("\n")
            print(args.contract)
            return 0
        contract = passport._json_file(args.contract)
        entry = validate(contract)
        if args.command == "validate":
            print("VALID", contract["application"], entry["model_sha256"])
            return 0
        registered = ROOT / entry["bundle"]
        model = ROOT / entry["model"]
        require(digest(passport._json_file(model)) == entry["model_sha256"], "registered model changed")
        options = dict(enabled=contract["enabled"], require_native=True)
        if args.command == "rehearse":
            require(not args.evidence.exists() and not args.output.exists(), "fresh outputs must be new")
            args.evidence.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / "acquired"
                script, *fixed = entry["runner"]
                try:
                    subprocess.run([sys.executable, str(ROOT / "scripts" / script), *fixed, "--output", str(folder)],
                                   cwd=ROOT, check=True)
                    checked_inputs(entry, folder)
                    measured = digest(passport._json_file(folder / "manifest.json"))
                    result = passport._gate(model, folder, acquired_manifest=measured, **options)
                finally:
                    if folder.is_dir():
                        shutil.copytree(folder, args.evidence)
        else:
            folder = args.bundle if args.bundle is not None else registered
            if folder.exists() and registered.is_dir():
                checked_inputs(entry, registered)
            result = passport.build_passport(model, folder,
                                             certificate_path=args.certificate, **options)
            if result["approved"] and not registered.is_dir():
                checked_inputs(entry, folder)
        passport.export(result, args.output)
        print(result["verdict"], contract["application"], result["certificate"]["status"], args.output / "index.html")
        return passport.CODES[result["verdict"]]
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError) as exc:
        print("INPUT OR ACQUISITION ERROR:", exc, file=sys.stderr)
        return 3
