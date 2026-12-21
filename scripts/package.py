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
            for item in sorted(path.parent.rglob("*")):
                if item.is_file() and "__pycache__" not in item.parts:
                    z.write(item, str(item.relative_to(path.parent.parent)))
    with zipfile.ZipFile(out / "openfinance-skills.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in paths:
            for item in sorted(path.parent.rglob("*")):
                if item.is_file() and "__pycache__" not in item.parts:
                    z.write(item, str(item))
    for path in out.glob("*.zip"):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None

if __name__ == "__main__":
    main()
