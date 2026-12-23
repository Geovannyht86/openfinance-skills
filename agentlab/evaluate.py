"""Offline rubric coverage, not a semantic judge or model benchmark."""
import json
import argparse
from pathlib import Path

def evaluate(cases, answers):
    results=[]
    for case in cases:
        answer=answers.get(case["id"])
        if not isinstance(answer,str) or not answer.strip():
            results.append({"id":case["id"],"status":"missing"})
            continue
        normalized=answer.casefold()
        missing=[x for x in case["expected"] if x.casefold() not in normalized]
        flagged=[x for x in case["forbidden"] if x.casefold() in normalized]
        results.append({"id":case["id"],"status":"review_required","missing_terms":missing,"flagged_terms":flagged})
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("answers",type=Path)
    args=p.parse_args()
    cases=json.loads(Path(__file__).with_name("cases.json").read_text())
    print(json.dumps(evaluate(cases,json.loads(args.answers.read_text())),indent=2))
