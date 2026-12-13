"""Standalone certificate checker. Supply the model, original evidence and candidate witness."""
import argparse
import json
from pathlib import Path
import sys
from ..scenario import parse_json
from .checker import verify_certificate
from .model import load_model


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model",type=Path)
    parser.add_argument("bundle",type=Path)
    parser.add_argument("certificate",type=Path)
    args=parser.parse_args()
    try:
        if args.certificate.stat().st_size>4_000_000:
            raise ValueError("candidate witness exceeds 4 MB")
        checked=verify_certificate(load_model(args.model),args.bundle,parse_json(args.certificate.read_bytes()))
    except (OSError,ValueError,RecursionError) as exc:
        print(json.dumps({"result":"REJECTED","error":str(exc)}),file=sys.stderr)
        return 3
    print(json.dumps(checked,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
