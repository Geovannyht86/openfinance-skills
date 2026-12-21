from pathlib import Path
import re

def validate(path):
    text = path.read_text(encoding="utf-8")
    parts = text.split("---\n", 2)
    if len(parts) != 3 or parts[0] != "":
        raise ValueError(f"{path}: missing frontmatter")
    fields = {}
    for line in parts[1].splitlines():
        key, sep, value = line.partition(": ")
        if not sep or key in fields:
            raise ValueError(f"{path}: invalid metadata")
        fields[key] = value
    name = fields.get("name", "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name)>64 or name != path.parent.name:
        raise ValueError(f"{path}: invalid name")
    if not 1 <= len(fields.get("description","")) <= 1024:
        raise ValueError(f"{path}: invalid description")
    if not parts[2].strip():
        raise ValueError(f"{path}: empty instructions")

if __name__ == "__main__":
    paths = sorted(Path("skills").glob("*/SKILL.md"))
    if len(paths) < 12:
        raise SystemExit("Missing skills")
    for path in paths:
        validate(path)
    print(f"Validated {len(paths)} skill files (local metadata subset)")
