"""CLI used by CI and the owner's local PC; errors never print private content."""
import argparse
from pathlib import Path
import os
import sys

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("source")
    p.add_argument("path",type=Path)
    from .download import MODELS
    models=tuple(MODELS)
    p=sub.add_parser("download")
    p.add_argument("model",choices=models)
    p.add_argument("model_path",type=Path)
    p=sub.add_parser("run")
    p.add_argument("model",choices=(*models,"kitten-mini-ananya"))
    p.add_argument("root",type=Path)
    p.add_argument("source",type=Path)
    p.add_argument("model_path",type=Path)
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    args=parser.parse_args()
    os.umask(0o077)
    try:
        if args.command=="source":
            from .source import private_source
            private_source(args.path)
        elif args.command=="download":
            from .download import download
            download(args.model,args.model_path)
        else:
            from .runner import run
            if not run(args.model,args.root,args.source,args.model_path,args.device):
                return 1
        return 0
    except Exception as exc:
        # Type only, because SDK exception bodies can contain input or tokens.
        print(f"{args.command}: {type(exc).__name__}; private audition held",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
