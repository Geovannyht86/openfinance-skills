"""Offline Wrangler TOML/JSON D1 and R2 isolation check. No remote access."""
import argparse
import json
import tomllib
from pathlib import Path

def check(config, development, production):
    env=config.get("env",{})
    if development == production or development not in env or production not in env:
        return ["distinct explicit environments required"]
    issues=[]
    for kind,key in (("d1_databases","database_id"),("r2_buckets","bucket_name")):
        ids=[]
        for name in (development,production):
            rows=env[name].get(kind,[])
            if not rows:
                issues.append(f"{name}: {kind} not declared")
            values=set()
            for row in rows:
                value=row.get(key)
                if not isinstance(value,str) or not value.strip():
                    issues.append(f"{name}: missing explicit {key}")
                else:
                    values.add(value.strip())
                if name==development and row.get("remote"):
                    issues.append(f"{name}: remote {kind} requires review")
            ids.append(values)
        if ids[0]&ids[1]:
            issues.append(f"shared {kind} across environments")
    return issues

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("config",type=Path)
    p.add_argument("--dev",required=True)
    p.add_argument("--prod",required=True)
    a=p.parse_args()
    raw=a.config.read_text()
    config=tomllib.loads(raw) if a.config.suffix==".toml" else json.loads(raw)
    issues=check(config,a.dev,a.prod)
    print(json.dumps({"scope":"offline D1/R2 only","issues":issues}))
    raise SystemExit(bool(issues))
