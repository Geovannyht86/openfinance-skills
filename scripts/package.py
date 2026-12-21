import zipfile
from pathlib import Path
from validate import validate

def main():
    out = Path("dist")
    out.mkdir(exist_ok=True)
    paths = sorted(Path("skills").glob("*/SKILL.md"))
    if len(paths) < 48:
        raise SystemExit("Missing skills")
    for path in paths:
        validate(path)
        with zipfile.ZipFile(out / (path.parent.name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
            for item in sorted(path.parent.rglob("*")):
                if item.is_file() and not item.is_symlink() and "__pycache__" not in item.parts:
                    z.write(item, str(item.relative_to(path.parent.parent)))
    with zipfile.ZipFile(out / "openfinance-skills.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in paths:
            for item in sorted(path.parent.rglob("*")):
                if item.is_file() and not item.is_symlink() and "__pycache__" not in item.parts:
                    z.write(item, str(item))
    with zipfile.ZipFile(out / "openfinance-plugin.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(".claude-plugin/plugin.json", ".claude-plugin/plugin.json")
        z.write("LICENSE", "LICENSE")
        for path in paths:
            for item in sorted(path.parent.rglob("*")):
                if item.is_file() and not item.is_symlink() and "__pycache__" not in item.parts:
                    z.write(item, str(item))
        for agent in sorted(Path("agents").glob("*.md")):
            z.write(agent, str(agent))
    with zipfile.ZipFile(out / "openfinance-plugin.zip") as z:
        import json
        assert json.loads(z.read(".claude-plugin/plugin.json"))["name"] == "openfinance"
        assert len([n for n in z.namelist() if n.endswith("/SKILL.md")]) == len(paths)
        assert len([n for n in z.namelist() if n.startswith("agents/") and n.endswith(".md")]) >= 16
    for path in out.glob("*.zip"):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None

if __name__ == "__main__":
    main()
