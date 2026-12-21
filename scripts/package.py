import zipfile
from pathlib import Path
from validate import validate

def main():
    out = Path("dist")
    out.mkdir(exist_ok=True)
    paths = sorted(Path("skills").glob("*/SKILL.md"))
    if len(paths) < 12:
        raise SystemExit("Missing skills")
    for path in paths:
        validate(path)
        with zipfile.ZipFile(out / (path.parent.name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
            z.write(path, f"{path.parent.name}/SKILL.md")
    with zipfile.ZipFile(out / "openfinance-skills.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in paths:
            z.write(path, str(path))
    for path in out.glob("*.zip"):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None

if __name__ == "__main__":
    main()
