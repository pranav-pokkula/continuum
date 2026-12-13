"""CONTINUUM offline command-line entry point."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from .baselines import compare
from .evidence import read_bundle, verify_bundle
from .planner import plan
from .native_adapter import require_supported
from .scenario import digest, load

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Explore a finite release rehearsal and verify its evidence.")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    commands = parser.add_subparsers(dest="command", required=True)
    def options(p):
        p.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
        return p
    def child(command, verb):
        return options(commands.add_parser(command).add_subparsers(dest="operation", required=True).add_parser(verb))
    options(commands.add_parser("doctor"))
    child("scenario","validate").add_argument("scenario", type=Path)
    for cmd in ("plan","explore","report"):
        sub = options(commands.add_parser(cmd))
        sub.add_argument("scenario", type=Path)
        sub.add_argument("--bundle", type=Path)
        sub.add_argument("--output", type=Path, help="write a new JSON report file")
    sub = child("experiment","run")
    sub.add_argument("scenario", type=Path)
    sub.add_argument("--output", type=Path, required=True)
    child("evidence","verify").add_argument("bundle", type=Path)
    options(commands.add_parser("replay")).add_argument("bundle", type=Path)
    options(commands.add_parser("evaluate"))
    args = parser.parse_args(argv)
    code = 0
    try:
        if args.command == "doctor":
            return subprocess.run([sys.executable,str(ROOT/"scripts/qnx.py"),"doctor",*(["--json"] if args.json else [])]).returncode
        if args.command == "evaluate":
            from .evaluation import evaluate
            result = evaluate()
            code = 0 if result["expectations_met"] else 1
        elif args.command == "experiment":
            scenario = load(args.scenario)
            require_supported(scenario)
            proc = subprocess.run([sys.executable,str(ROOT/"scripts/qnx.py"),"run","--output",str(args.output)],
                                  stdout=subprocess.PIPE, text=True) if args.json else subprocess.run(
                                      [sys.executable,str(ROOT/"scripts/qnx.py"),"run","--output",str(args.output)])
            if proc.returncode:
                raise ValueError(f"native experiment stopped (exit {proc.returncode}); inspect target readiness and run artifacts")
            result = verify_bundle(args.output)
        elif args.command == "evidence":
            result = {"integrity":"verified", "metadata":verify_bundle(args.bundle)}
        elif args.command == "replay":
            meta, events = read_bundle(args.bundle)
            result = {"mode":"recorded_event_replay","classification":meta["classification"],"metadata":meta,"events":events}
        elif args.command == "scenario":
            s = load(args.scenario)
            result = {"valid":True, "id":s["id"], "sha256":digest(s)}
        else:
            s = load(args.scenario)
            result = plan(s, args.bundle)
            result["baselines"] = compare(s, result)
            if args.output:
                with args.output.open("x") as out:
                    json.dump(result, out, indent=2)
                    out.write("\n")
            code = {"PASS":0,"FAIL":1,"INCONCLUSIVE":2}[result["verdict"]]
        if args.json or args.command in {"explore","replay","evidence","scenario","experiment","evaluate","report"}:
            print(json.dumps(result, indent=2))
        else:
            print(f"{result['id']}  {result['verdict']}  [{result['classification']}]")
            print("Normal sequence:", " → ".join(result["normal_sequence"]) or "no verified sequence")
            for name, choice in result["policy"].items():
                branches = ", ".join(f"{b['outcome']} → {b['to']}" for b in choice["branches"])
                print(f"  {name}: {choice['action']} ({branches})")
            for msg in result["blockers"]:
                print("  •",msg)
            cov = result["coverage"]
            print(f"{cov['evidenced_edges']}/{cov['total_edges']} modeled edges have conclusive observations.")
        return code
    except (OSError, ValueError) as exc:
        if args.json:
            print(json.dumps({"error":str(exc),"verdict":"INCONCLUSIVE"}))
        else:
            print(f"continuum: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
