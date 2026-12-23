"""Inventory and inspect local plugin ZIPs without installing or executing them."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from agentshield import inspect

def inventory(path):
    if path.stat().st_size>25_000_000:
        raise ValueError("archive too large")
    findings=inspect(path)
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        return {"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                "skills":sorted(n for n in names if n.endswith("/SKILL.md")),
                "agents":sorted(n for n in names if n.startswith("agents/") and n.endswith(".md")),
                "manifest_present":".claude-plugin/plugin.json" in names,
                "findings":findings,"status":"review_required"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    a=p.parse_args()
    print(json.dumps(inventory(a.archive),indent=2))
