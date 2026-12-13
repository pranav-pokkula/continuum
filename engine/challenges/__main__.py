import argparse
import json
import sys
from pathlib import Path
from ..scenario import digest, parse_json
from . import analyze, certify, load_model, synthesize, verify_certificate


def main():
    p=argparse.ArgumentParser(description="Analyze finite partially observable recovery policies.")
    p.add_argument("command",choices=("validate","analyze","synthesize","certify","verify"))
    p.add_argument("model",type=Path)
    p.add_argument("--bundle",type=Path)
    p.add_argument("--enable",action="append",default=[])
    p.add_argument("--certificate",type=Path)
    p.add_argument("--output",type=Path,help="new output JSON file")
    args=p.parse_args()
    try:
        model=load_model(args.model)
        if args.command=="validate":
            result={"valid":True,"model_sha256":digest(model)}
        elif args.command=="analyze":
            result=analyze(model,args.bundle,args.enable)
        elif args.command=="synthesize":
            result=synthesize(model,args.bundle)
        elif args.command=="certify":
            result=certify(model,args.bundle,args.enable)
        else:
            if not args.certificate or args.certificate.stat().st_size>4_000_000:
                raise ValueError("supply a certificate file no larger than 4 MB")
            result=verify_certificate(model,args.bundle,parse_json(args.certificate.read_bytes()))
        out=json.dumps(result,indent=2)+"\n"
        if args.output:
            with args.output.open("x") as handle:
                handle.write(out)
        else:
            sys.stdout.write(out)
        return {"FAIL":1,"INCONCLUSIVE":2}.get(result.get("verdict"),0)
    except (OSError,ValueError,RecursionError) as error:
        print(json.dumps({"result":"REJECTED","error":str(error)}),file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
