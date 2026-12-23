"""Validate declared release evidence; does not independently authenticate it."""
import json
import argparse
from pathlib import Path
import re

def check(record):
    issues=[]
    sha=record.get("commit","")
    if not isinstance(sha,str) or not re.fullmatch("[0-9a-f]{40}",sha):
        issues.append("invalid commit")
    if record.get("ci_commit")!=sha:
        issues.append("CI commit mismatch")
    for key in ("ci_passed","environment_verified","backup_verified","rollback_rehearsed","authorized"):
        if record.get(key) is not True:
            issues.append(f"{key}: missing affirmative evidence")
    return issues

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("record",type=Path)
    a=p.parse_args()
    issues=check(json.loads(a.record.read_text()))
    print(json.dumps({"scope":"declared evidence only","issues":issues}))
    raise SystemExit(bool(issues))
