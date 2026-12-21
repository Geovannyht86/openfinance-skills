import unittest
import importlib.util
from pathlib import Path

def load(path):
    spec=importlib.util.spec_from_file_location("tool",Path(path))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

isolation=load("skills/cloudflare-workers/scripts/isolation.py")
gate=load("skills/web-release-gate/scripts/release_gate.py")

class WebToolsTests(unittest.TestCase):
    def test_isolation(self):
        def env(s):
            return {"d1_databases":[{"database_id":s}],"r2_buckets":[{"bucket_name":s}]}
        cfg={"env":{"dev":env("a"),"prod":env("b")}}
        self.assertEqual(isolation.check(cfg,"dev","prod"),[])
        cfg["env"]["prod"]=env("a")
        self.assertEqual(len(isolation.check(cfg,"dev","prod")),2)
    def test_missing(self):
        self.assertTrue(isolation.check({},"dev","prod"))
        self.assertTrue(gate.check({}))
    def test_gate(self):
        sha="a"*40
        record=dict(commit=sha,ci_commit=sha,ci_passed=True,environment_verified=True,backup_verified=True,rollback_rehearsed=True,authorized=True)
        self.assertEqual(gate.check(record),[])
        record["authorized"]="true"
        self.assertTrue(gate.check(record))
