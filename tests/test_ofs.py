"""Installer and AI Environment Doctor tests on a synthetic Claude config dir.

A fake `claude` binary records each call and emulates the plugin CLI state files,
so no real configuration, network or account is touched.
"""
import contextlib, io, json, os, shutil, stat, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ofs  # noqa: E402

FAKE = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
cfg = Path(os.environ["CLAUDE_CONFIG_DIR"])
open(cfg / "calls.log", "a").write(" ".join(sys.argv[1:]) + "\n")
if os.environ.get("FAKE_FAIL") and sys.argv[2:3] == [os.environ["FAKE_FAIL"]]:
    sys.exit(1)
def rw(rel, f):
    p = cfg / rel; d = json.loads(p.read_text()) if p.exists() else {}
    f(d); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(d))
a = sys.argv[2:]
if a[:2] == ["marketplace", "add"]:
    rw("plugins/known_marketplaces.json", lambda d: d.update({"openfinance-skills": {"source": a[2]}}))
elif a[:2] == ["marketplace", "remove"]:
    rw("plugins/known_marketplaces.json", lambda d: d.pop(a[2], None))
elif a[0] == "install":
    rw("plugins/installed_plugins.json", lambda d: d.setdefault("plugins", {}).update({a[1]: [{"scope": "user", "installPath": "/x"}]}))
    rw("settings.json", lambda d: d.setdefault("enabledPlugins", {}).update({a[1]: True}))
elif a[0] == "uninstall":
    rw("plugins/installed_plugins.json", lambda d: d.get("plugins", {}).pop(a[1], None))
    rw("settings.json", lambda d: d.get("enabledPlugins", {}).pop(a[1], None))
elif a[0] in ("enable", "disable"):
    rw("settings.json", lambda d: d.setdefault("enabledPlugins", {}).update({a[1]: a[0] == "enable"}))
'''


REVIEWERS = {"open-auditor", "open-security", "web-architect", "web-security-auditor", "web-privacy-reviewer",
             "web-release-manager", "web-incident-manager", "open-business", "open-entrepreneur", "open-legal", "open-research"}
BASH_ALLOWED = {"open-cto", "web-platform-engineer", "web-qa-engineer",  # builders run tests
                "open-cfo", "open-risk"}  # Decimal calculations; instructed never to write


class OfsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = self.tmp / ".claude"
        (self.cfg / "skills").mkdir(parents=True)
        (self.cfg / "settings.json").write_text(json.dumps({"theme": "auto", "enabledPlugins": {"other@x": True}}))
        fake = self.tmp / "claude"
        fake.write_text(FAKE)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.env = {"CLAUDE_CONFIG_DIR": str(self.cfg), "OFS_CLAUDE_BIN": str(fake), "OFS_CLAUDE_JSON": str(self.tmp / "none.json")}
        self.old = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)
        # legacy state seen on a real machine: personal copy, synced skill copy, agent packed as a skill
        shutil.copytree(ofs.REPO / "skills" / "loan-calculator", self.cfg / "skills" / "loan-calculator")
        sync = self.cfg / "plugins" / "synced" / "bucket"
        allin = sync / "openfinance"  # the Desktop all-in-one upload, synced back to Claude Code
        (allin / ".claude-plugin").mkdir(parents=True)
        (allin / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "openfinance"}))
        shutil.copytree(ofs.REPO / "skills" / "fraud-detection", allin / "skills" / "fraud-detection")
        for name, body in (("credit-risk", (ofs.REPO / "skills/credit-risk/SKILL.md").read_text()),
                           ("open-cfo", "---\nname: open-cfo\ndescription: d\n---\nx\n")):
            (sync / name / ".claude-plugin").mkdir(parents=True)
            (sync / name / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": name}))
            (sync / name / "skills" / name).mkdir(parents=True)
            (sync / name / "skills" / name / "SKILL.md").write_text(body)

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.tmp)

    def quiet(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            ofs.main(list(argv))
        return out.getvalue()

    def codes(self):
        return {f["code"] for f in ofs.diagnose(self.cfg)}

    def calls(self):
        p = self.cfg / "calls.log"
        return p.read_text().splitlines() if p.exists() else []

    def test_marketplace_partition_is_complete_and_disjoint(self):
        comp = ofs.components(ofs.marketplace())
        skills = [s for sk, _ in comp.values() for s in sk]
        agents = [a for _, ag in comp.values() for a in ag]
        self.assertEqual(sorted(skills), sorted(p.parent.name for p in (ofs.REPO / "skills").glob("*/SKILL.md")))
        self.assertEqual(sorted(agents), sorted(p.stem for p in (ofs.REPO / "subagents").glob("*.md")))
        self.assertEqual(len(skills), len(set(skills)))
        self.assertFalse((ofs.REPO / "agents").exists(), "agents/ is scanned by default and would load every agent in every plugin")

    def test_agents_have_least_privilege_and_no_opus(self):
        for f in (ofs.REPO / "subagents").glob("*.md"):
            fm = ofs.frontmatter(f.read_text())
            self.assertEqual(fm["name"], f.stem)
            self.assertGreater(len(fm["description"]), 40, f)
            self.assertIn(fm.get("model"), ("sonnet", "haiku"), f)
            tools = {t.strip() for t in fm["tools"].split(",")}
            self.assertNotIn("Agent", tools)
            self.assertTrue(tools <= {"Read", "Grep", "Glob", "Bash", "Edit", "Write", "Skill", "WebFetch", "WebSearch"}, f)
            if f.stem in REVIEWERS:  # read-only must not depend on interactive permission prompts
                self.assertFalse(tools & {"Edit", "Write", "Bash", "NotebookEdit"}, f"{f.stem} is a reviewer")
            if "Bash" in tools:
                self.assertIn(f.stem, BASH_ALLOWED, f"{f.stem} must justify Bash")

    def test_diagnose_is_read_only_and_finds_legacy_duplicates(self):
        before = {p: p.read_bytes() for p in self.cfg.rglob("*") if p.is_file()}
        codes = self.codes()
        self.assertEqual(before, {p: p.read_bytes() for p in self.cfg.rglob("*") if p.is_file()})
        self.assertTrue({"DUP_PERSONAL_SKILL", "DUP_SYNCED_SKILL", "AGENT_AS_SKILL", "NOT_INSTALLED"} <= codes, codes)
        self.assertEqual(self.calls(), [])

    def test_dry_run_changes_nothing(self):
        before = {p: p.read_bytes() for p in self.cfg.rglob("*") if p.is_file()}
        out = self.quiet("dry-run")
        self.assertIn("DRY", out)
        self.assertNotIn(str(Path.home()), out)
        self.assertEqual(before, {p: p.read_bytes() for p in self.cfg.rglob("*") if p.is_file()})

    def test_install_is_idempotent_and_preserves_settings(self):
        self.quiet("install")
        first = self.calls()
        self.assertEqual(sum("install openfinance-" in c for c in first), 4)
        self.assertIn("plugin disable credit-risk@synced", first)
        self.assertIn("plugin disable open-cfo@synced", first)
        self.assertIn("plugin disable openfinance@synced", first, "the all-in-one Desktop upload must not duplicate local plugins")
        self.assertFalse((self.cfg / "skills" / "loan-calculator").exists())
        s = json.loads((self.cfg / "settings.json").read_text())
        self.assertEqual(s["theme"], "auto")
        self.assertTrue(s["enabledPlugins"]["other@x"])
        self.assertIn("nothing to do", self.quiet("install"))
        self.assertEqual(self.calls(), first, "second run must not call the CLI again")
        self.quiet("verify")

    def test_divergent_personal_skill_is_never_moved(self):
        (self.cfg / "skills" / "loan-calculator" / "LOCAL_NOTES.md").write_text("local improvement")
        self.assertIn("DIVERGENT_PERSONAL_SKILL", self.codes())
        self.quiet("install")
        self.assertTrue((self.cfg / "skills" / "loan-calculator" / "LOCAL_NOTES.md").exists())

    def test_rollback_restores_previous_state(self):
        before = (self.cfg / "settings.json").read_text()
        self.quiet("install")
        self.quiet("rollback")
        self.assertEqual((self.cfg / "settings.json").read_text(), before)
        self.assertTrue((self.cfg / "skills" / "loan-calculator" / "SKILL.md").exists())
        self.assertIn("plugin marketplace remove openfinance-skills", self.calls())
        self.assertEqual(sum(c.startswith("plugin uninstall") for c in self.calls()), 4)

    def test_rollback_keeps_later_legitimate_changes(self):
        self.quiet("install")
        s = json.loads((self.cfg / "settings.json").read_text())
        s["theme"] = "dark"                                # unrelated later change
        s["enabledPlugins"]["credit-risk@synced"] = True   # user deliberately re-enabled it
        s["enabledPlugins"]["new@x"] = True
        (self.cfg / "settings.json").write_text(json.dumps(s))
        out = self.quiet("rollback")
        s = json.loads((self.cfg / "settings.json").read_text())
        self.assertEqual(s["theme"], "dark")
        self.assertTrue(s["enabledPlugins"]["credit-risk@synced"])
        self.assertTrue(s["enabledPlugins"]["new@x"])
        self.assertNotIn("open-cfo@synced", s["enabledPlugins"], "our own disable is undone")
        self.assertIn("skip credit-risk@synced", out)

    def test_concurrent_run_is_refused(self):
        held = ofs.lock(self.cfg)
        try:
            with self.assertRaises(SystemExit) as e:
                self.quiet("install")
            self.assertIn("lock", str(e.exception))
        finally:
            held.close()
        self.quiet("install")  # lock released

    def test_interrupted_install_rolls_back_only_completed_steps(self):
        os.environ["FAKE_FAIL"] = "install"
        try:
            with self.assertRaises(SystemExit):
                self.quiet("install")
        finally:
            os.environ.pop("FAKE_FAIL")
        j = json.loads(next((self.cfg / "backups").glob("*/actions.json")).read_text())
        self.assertFalse(j["complete"])
        self.assertEqual([e["cmd"][1] for e in j["done"]], ["marketplace"])
        self.quiet("rollback")
        self.assertEqual(self.calls()[-1], "plugin marketplace remove openfinance-skills")
        self.assertFalse(any(c.startswith("plugin uninstall") for c in self.calls()))

    def test_profile_rollback_only_reverts_own_keys(self):
        proj = self.tmp / "p"
        (proj / ".claude").mkdir(parents=True)
        (proj / ".claude" / "settings.local.json").write_text(json.dumps({"enabledPlugins": {"mine@x": True}, "env": {"A": "1"}}))
        self.quiet("profile", "web", "--project", str(proj))
        self.quiet("rollback")
        self.assertEqual(json.loads((proj / ".claude" / "settings.local.json").read_text()),
                         {"enabledPlugins": {"mine@x": True}, "env": {"A": "1"}})

    def test_report_redacts_private_data(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ofs.report([{"severity": "high", "code": "X", "fix": "",
                         "detail": f"{Path.home()}/proj postgresql://admin:Sup3rS3cret@db:5432/x password=hunter2"}])
        text = out.getvalue()
        for leak in (str(Path.home()), "Sup3rS3cret", "hunter2"):
            self.assertNotIn(leak, text)
        self.assertIn("~/proj", text)

    def test_interrupted_install_is_completed_by_repair(self):
        os.environ["FAKE_FAIL"] = "install"
        try:
            with self.assertRaises(SystemExit):
                self.quiet("install")
        finally:
            os.environ.pop("FAKE_FAIL")
        self.quiet("repair")
        self.quiet("verify")

    def test_profiles_and_update_keep_choice(self):
        self.quiet("install", "--profile", "finance")
        ep = json.loads((self.cfg / "settings.json").read_text())["enabledPlugins"]
        self.assertTrue(ep["openfinance-finance@openfinance-skills"])
        self.assertNotIn("openfinance-web@openfinance-skills", ep)
        proj = self.tmp / "proj"
        self.quiet("profile", "minimal", "--project", str(proj))
        local = json.loads((proj / ".claude" / "settings.local.json").read_text())["enabledPlugins"]
        self.assertFalse(any(local.values()))
        self.quiet("update")
        self.assertFalse(any("install openfinance-web" in c for c in self.calls()))

    def test_resync_duplicate_is_redisabled_by_update(self):
        self.quiet("install")
        s = json.loads((self.cfg / "settings.json").read_text())
        s["enabledPlugins"].pop("credit-risk@synced")  # claude.ai sync brought it back
        (self.cfg / "settings.json").write_text(json.dumps(s))
        self.assertIn("DUP_SYNCED_SKILL", self.codes())
        self.quiet("update")
        self.assertNotIn("DUP_SYNCED_SKILL", self.codes())

    def test_adversarial_inputs(self):
        bad = self.cfg / "plugins" / "synced" / "bucket" / "evil" / ".claude-plugin"
        bad.mkdir(parents=True)
        (bad / "plugin.json").write_text("{not json")
        (self.cfg / "settings.local.json").write_text(json.dumps({"permissions": {"allow": ["Bash(/bin/bash -c ' *)", "Bash(psql *)", "Read(./x)", "Bash(bash -c 'shasum -c SUMS')"]}}))
        (self.tmp / "cj.json").write_text(json.dumps({"projects": {"/p": {"mcpServers": {"pg": {"command": "postgres-mcp", "args": []}}}}}))
        os.environ["OFS_CLAUDE_JSON"] = str(self.tmp / "cj.json")
        f = {x["code"]: x["detail"] for x in ofs.diagnose(self.cfg)}
        self.assertIn("INVALID_MANIFEST", f)
        self.assertIn("psql", f["BROAD_ALLOW"])
        self.assertNotIn("Read(./x)", f["BROAD_ALLOW"])
        self.assertIn("/bin/bash -c", f["BROAD_ALLOW"])
        self.assertNotIn("shasum", f["BROAD_ALLOW"], "exact commands are not broad")
        self.assertIn("MCP_DB_UNRESTRICTED", f)
        with self.assertRaises(SystemExit):
            self.quiet("profile", "../etc")


if __name__ == "__main__":
    unittest.main()
