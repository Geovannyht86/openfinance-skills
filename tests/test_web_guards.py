import unittest
from test_web_tools import load

access=load("skills/web-authorization/scripts/access_guard.py")
backup=load("skills/web-backup-recovery/scripts/manifest_guard.py")

class GuardsTests(unittest.TestCase):
    def test_access(self):
        key=("analyst","read","own")
        policy={key:True}
        row=dict(role="analyst",action="read",resource="own",allowed=True)
        self.assertEqual(access.check(policy,[row]),[])
        self.assertTrue(access.check(policy,[]))
        self.assertTrue(access.check({},[row]))
    def test_backup(self):
        expected={"synthetic":"a"*64}
        self.assertEqual(backup.check(expected,expected),[])
        self.assertTrue(backup.check(expected,{"synthetic":"b"*64}))
        self.assertTrue(backup.check({},{}))
