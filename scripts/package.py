"""Build distributable archives from the canonical skills/ and subagents/ trees.

dist/<skill>.zip               one skill per archive (claude.ai "Upload skill", other agents)
dist/openfinance-skills.zip    every skill, flat skills/ tree
dist/openfinance-<area>.zip    one Claude plugin per marketplace entry, for claude.ai
                               "Upload plugin" (Chat loads skills; Cowork and Code also
                               load agents/). Generated from marketplace.json, so the
                               uploaded plugin and the Claude Code install never diverge.
dist/openfinance.zip           all four entries merged into one plugin (51 skills, 17 agents):
                               the single upload for Claude Desktop and Cowork
dist/SHA256SUMS
"""
import hashlib, json, zipfile
from pathlib import Path
from validate import validate

FIXED = (1980, 1, 1, 0, 0, 0)  # reproducible archives: same input, same bytes


def add(z, src, arc):
    info = zipfile.ZipInfo(arc, FIXED)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    z.writestr(info, Path(src).read_bytes())


def files(d):
    return [p for p in sorted(Path(d).rglob("*")) if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts]


def main():
    out = Path("dist")
    out.mkdir(exist_ok=True)
    for old in out.glob("*.zip"):
        old.unlink()
    paths = sorted(Path("skills").glob("*/SKILL.md"))
    if len(paths) < 48:
        raise SystemExit("Missing skills")
    for path in paths:
        validate(path)
        with zipfile.ZipFile(out / (path.parent.name + ".zip"), "w") as z:
            for item in files(path.parent):
                add(z, item, str(item.relative_to(path.parent.parent)))
    with zipfile.ZipFile(out / "openfinance-skills.zip", "w") as z:
        for path in paths:
            for item in files(path.parent):
                add(z, item, str(item))
    market = json.loads(Path(".claude-plugin/marketplace.json").read_text())
    entries = list(market["plugins"])
    entries.append({"name": "openfinance", "version": entries[0]["version"],
                    "description": "OpenFinance: all finance, web, business and engineering skills and subagents",
                    "skills": [s for e in entries for s in e["skills"]], "agents": [a for e in entries for a in e["agents"]]})
    assert len(set(entries[-1]["skills"])) == len(entries[-1]["skills"]) and len(set(entries[-1]["agents"])) == len(entries[-1]["agents"])
    for entry in entries:
        manifest = {k: entry[k] for k in ("name", "version", "description")}
        manifest["author"] = market["owner"]
        with zipfile.ZipFile(out / f"{entry['name']}.zip", "w") as z:
            info = zipfile.ZipInfo(".claude-plugin/plugin.json", FIXED)
            info.external_attr = 0o644 << 16
            z.writestr(info, json.dumps(manifest, indent=2) + "\n")
            add(z, "LICENSE", "LICENSE")
            for s in entry["skills"]:
                for item in files(s):
                    add(z, item, str(item))
            for a in entry["agents"]:
                add(z, a, "agents/" + Path(a).name)  # default agents/ dir inside a single-plugin archive
        with zipfile.ZipFile(out / f"{entry['name']}.zip") as z:
            names = z.namelist()
            assert json.loads(z.read(".claude-plugin/plugin.json"))["name"] == entry["name"]
            assert len([n for n in names if n.endswith("/SKILL.md")]) == len(entry["skills"])
            assert len([n for n in names if n.startswith("agents/")]) == len(entry["agents"])
            assert not any(n.startswith("bin/") for n in names)  # claude.ai and Cowork refuse plugins with bin/
    for path in out.glob("*.zip"):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(out.glob("*.zip")))
    (out / "SHA256SUMS").write_text(sums)


if __name__ == "__main__":
    main()
