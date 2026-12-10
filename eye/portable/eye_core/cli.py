import argparse, json
from pathlib import Path
from .research import make_report
from .store import Store

def main():
    p=argparse.ArgumentParser(prog="eye",description="EYE portable public business research")
    p.add_argument("query",nargs="*"); p.add_argument("--json",action="store_true")
    args=p.parse_args()
    if not args.query: p.print_help(); return
    report=make_report(" ".join(args.query))
    report["history_id"]=Store(Path(__file__).resolve().parent.parent/"data").save(report)
    if args.json: print(json.dumps(report,indent=2)); return
    print(f"EYE | {report['query']} | {report['result_count']} source(s)")
    for i,s in enumerate(report["sources"],1):
        print(f"\\n{i}. {s['title']}\\n   {s['match_basis']}\\n   {s['url']}\\n   {s['snippet']}")
    if not report["sources"]: print(report["summary"])
