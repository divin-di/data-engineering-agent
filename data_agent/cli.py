"""CLI for deterministic demo, investigation and evaluation."""
import argparse
import json
from pathlib import Path
from .seed import create_database
from .warehouse import Warehouse
from .tools import ToolSession
from .agent import investigate

DEFAULT=Path(".local/telemetry.db")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,default=DEFAULT)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("init",help="Create synthetic metadata database")
    ask=sub.add_parser("ask",help="Investigate an incident or ask a metadata question")
    ask.add_argument("question")
    ask.add_argument("--provider",choices=["offline","openai"],default="offline")
    ask.add_argument("--json",action="store_true")
    sub.add_parser("eval",help="Run offline incident and safety evaluation")
    args=p.parse_args(argv)
    if args.command=="init":
        print(create_database(args.db))
        return 0
    if args.command=="eval":
        from .evaluate import evaluate
        result=evaluate(Warehouse(args.db))
        print(json.dumps(result,indent=2))
        return int(result["passed"]!=result["total"])
    session=ToolSession(Warehouse(args.db))
    if args.provider=="openai":
        from .llm import investigate_llm
        result=investigate_llm(args.question,session)
    else:
        result=investigate(args.question,session)
    print(json.dumps(result.as_dict(),indent=2) if args.json else result.markdown())
    return 0

if __name__=="__main__":
    raise SystemExit(main())
