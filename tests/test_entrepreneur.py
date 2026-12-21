import importlib.util
import unittest
from datetime import date
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"skills/colombia-business-start/scripts/checklist.py"
spec=importlib.util.spec_from_file_location("entrepreneur_checklist",p)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class EntrepreneurTests(unittest.TestCase):
    def test_unverified_and_expired(self):
        d={"scope":"test","reviewed":None,"review_interval_days":30,"rules":[],"review_required":[]}
        today=date(2026,12,21)
        self.assertEqual(mod.checklist(d,today)["source_status"],"reverification_required")
        d.update(reviewed="2026-12-01",verification_status="verified")
        self.assertEqual(mod.checklist(d,today)["source_status"],"within_review_window")
        self.assertEqual(mod.checklist(d,date(2027,2,1))["source_status"],"reverification_required")
        self.assertFalse(mod.checklist(d,today)["complete"])
