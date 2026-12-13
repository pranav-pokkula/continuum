#!/usr/bin/env python3
"""Compare functional observations while allowing process IDs and acquisition IDs to differ."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.evidence import read_bundle


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("first",type=Path)
    p.add_argument("repeat",type=Path)
    args=p.parse_args()
    first, rows=read_bundle(args.first)
    other, repeated=read_bundle(args.repeat)
    for field in ("scenario_sha256","classification","binary_sha256"):
        if first[field] != other[field]:
            p.exit(1,f"Different {field}\n")
    if not first["complete"] or not other["complete"] or first["id"]==other["id"]:
        p.exit(1,"Expected two distinct complete acquisitions\n")
    if len(rows)!=len(repeated):
        p.exit(1,"Different numbers of events\n")
    for i,(a,b) in enumerate(zip(rows,repeated),1):
        if {k:v for k,v in a.items() if k!="pids"}!={k:v for k,v in b.items() if k!="pids"}:
            p.exit(1,f"Functional observation differs on line {i}\n")
    print(f"Verified distinct {first['classification']} runs with identical artifacts and {len(rows)} matching functional observations.")

if __name__=="__main__":
    main()
