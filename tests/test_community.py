import unittest
import tempfile
import zipfile
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"community"))
from opencontext import build
from skillhub import inventory

class CommunityTests(unittest.TestCase):
    def test_context(self):
        self.assertEqual(build({"goal":"demo"})["schema_version"],1)
        with self.assertRaises(ValueError):
            build({"goal":"demo","secret":"x"})
    def test_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("skills/demo/SKILL.md","demo")
                z.writestr("../unsafe","x")
                z.writestr("hooks/run.sh","echo demo")
            result=inventory(p)
            self.assertEqual(len(result["skills"]),1)
            self.assertIn("unsafe archive path",result["findings"])
            self.assertEqual(result["status"],"review_required")
