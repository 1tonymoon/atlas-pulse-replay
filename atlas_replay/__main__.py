"""Run: python -m atlas_replay fixtures/synthetic.json"""
import argparse
import json
import sys
from pathlib import Path
from .core import evaluate


def unique_object(pairs):
    result={}
    for key, value in pairs:
        if key in result: raise ValueError(f"duplicate key: {key}")
        result[key]=value
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description="Offline swap quote regression runner")
    parser.add_argument("file", type=Path, help="JSON fixture suite")
    args=parser.parse_args(argv)
    try:
        payload=json.loads(args.file.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        if not isinstance(payload,dict) or payload.get("schema_version") != 1 or not isinstance(payload.get("cases"),list) or not payload["cases"]:
            raise ValueError("expected schema_version 1 with nonempty cases")
        results=[]
        seen=set()
        for case in payload["cases"]:
            if not isinstance(case,dict) or not isinstance(case.get("id"),str) or not case["id"] or case["id"] in seen:
                raise ValueError("case IDs must be nonempty and unique")
            seen.add(case["id"])
            expected=case.get("expected")
            if not isinstance(expected,list) or not expected or not all(isinstance(x,str) for x in expected):
                raise ValueError("each case needs expected findings")
            actual=list(evaluate(case.get("observation")))
            results.append({"id":case["id"],"expected":expected,"actual":actual,"match":actual==expected})
        passed=sum(x["match"] for x in results)
        print(json.dumps({"cases":len(results),"matched":passed,"results":results},indent=2,sort_keys=True))
        return 0 if passed==len(results) else 1
    except (OSError,ValueError,UnicodeError) as e:
        print(f"Invalid fixture: {e}",file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
