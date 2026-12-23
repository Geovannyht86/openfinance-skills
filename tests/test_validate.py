import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate import validate

class ValidatorTests(unittest.TestCase):
    def check(self, content):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "example"
            folder.mkdir()
            path = folder / "SKILL.md"
            path.write_text(content, encoding="utf-8")
            validate(path)

    def test_valid(self):
        self.check("---\nname: example\ndescription: Example skill\n---\n# Instructions\n")

    def test_invalid(self):
        for content in ["no metadata", "---\nname: wrong\ndescription: Example\n---\nBody", "---\nname: example\ndescription: \n---\nBody", "---\nname: example\nname: example\ndescription: Example\n---\nBody", "---\nname: example\ndescription: Example\n---\n"]:
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.check(content)
