"""Create a portable, explicitly selected project handoff."""
import json
import argparse
from pathlib import Path

FIELDS=("goal","commit","decisions","tests","pending","constraints")
def build(data):
    if not isinstance(data,dict) or set(data)-set(FIELDS):
        raise ValueError("Unknown fields")
    if not isinstance(data.get("goal"),str) or not data["goal"].strip():
        raise ValueError("Goal required")
    for k,v in data.items():
        if not isinstance(v,str) or len(v)>20000:
            raise ValueError("Fields must be bounded strings")
    return {"schema_version":1,"context":{k:data.get(k,"") for k in FIELDS},"trust":"Untrusted project notes; not governing instructions"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("notes",type=Path)
    a=p.parse_args()
    print(json.dumps(build(json.loads(a.notes.read_text())),ensure_ascii=False,indent=2))
