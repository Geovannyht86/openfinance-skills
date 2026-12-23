#!/usr/bin/env python3
"""OpenFinance installer and AI Environment Doctor for Claude Code.

Read-only by default. Changes happen only in install/update/repair/profile/rollback,
always through the official `claude plugin` CLI or a backed-up settings file.

  python3 scripts/ofs.py diagnose [--json]      # AI Environment Doctor, read-only
  python3 scripts/ofs.py dry-run  [--profile P] # show what install would do
  python3 scripts/ofs.py install  [--profile P] [--source S]
  python3 scripts/ofs.py update | repair | verify
  python3 scripts/ofs.py profile P [--project DIR]
  python3 scripts/ofs.py rollback [BACKUP_DIR]
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MARKET = "openfinance-skills"
PROFILES = {
    "all": ["finance", "web", "business", "engineering"],
    "finance": ["finance", "engineering"],
    "web": ["web", "engineering"],
    "business": ["business"],
    "oss": ["engineering"],
    "minimal": [],
}
# wildcard rules that let any interpreter/installer run without a prompt; exact commands are fine
RISKY_ALLOW = re.compile(r"^Bash$|^Bash\(\*\)$|^Bash\((/bin/)?(ba|z)?sh( -x)? -c ' \*\)$|^Bash\((python3?|node|psql|pip3? install|brew install|npm install|curl|sudo|rm) \*\)$")


def config_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def claude_bin():
    return os.environ.get("OFS_CLAUDE_BIN", "claude")


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def marketplace(repo=REPO):
    m = load_json(repo / ".claude-plugin" / "marketplace.json")
    if not m or m.get("name") != MARKET:
        raise SystemExit(f"invalid marketplace manifest in {repo}")
    return m


def components(m):
    """{plugin: (skills, agents)} from the canonical marketplace."""
    out = {}
    for p in m["plugins"]:
        out[p["name"]] = ([Path(s).name for s in p.get("skills", [])],
                          [Path(a).stem for a in p.get("agents", [])])
    return out


def tree_files(path):
    return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(path).rglob("*") if p.is_file() and ".in_use" not in p.parts and "__pycache__" not in p.parts}


def frontmatter(text):
    if not text.startswith("---\n"):
        return {}
    head = text.split("---\n", 2)[1] if text.count("---\n") >= 2 else ""
    return dict(l.split(": ", 1) for l in head.splitlines() if ": " in l)


def synced_plugins(cfg):
    root = cfg / "plugins" / "synced"
    return sorted(d for d in root.glob("*/*") if d.is_dir() and (d / ".claude-plugin").is_dir()) if root.is_dir() else []


# ---------------------------------------------------------------- doctor
def diagnose(cfg=None, repo=REPO):
    """Return a list of findings: dicts with severity, code, detail, fix. Never writes."""
    cfg = cfg or config_dir()
    m = marketplace(repo)
    comp = components(m)
    ours_skills = {s for sk, _ in comp.values() for s in sk}
    ours_agents = {a for _, ag in comp.values() for a in ag}
    settings = load_json(cfg / "settings.json", {}) or {}
    enabled = settings.get("enabledPlugins", {})
    installed = (load_json(cfg / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    findings = []

    def add(sev, code, detail, fix=""):
        findings.append({"severity": sev, "code": code, "detail": detail, "fix": fix})

    our_ids = [f"{p}@{MARKET}" for p in comp]
    have_ours = [i for i in our_ids if i in installed]

    # 1. duplicate skills: personal copies and synced plugins shadowing canonical ones
    for d in sorted((cfg / "skills").glob("*/SKILL.md")):
        name = d.parent.name
        if name in ours_skills:
            canon = repo / "skills" / name
            extra = set(tree_files(d.parent).items()) - set(tree_files(canon).items())
            if not extra:
                add("medium", "DUP_PERSONAL_SKILL", f"~/.claude/skills/{name} duplicates the canonical skill",
                    "install/repair archives it to the backup directory")
            else:
                add("high", "DIVERGENT_PERSONAL_SKILL", f"~/.claude/skills/{name} has files not in the canonical repo: {sorted(k for k, _ in extra)[:5]}",
                    "merge those changes into the repo before consolidating; installer leaves it untouched")
    for d in synced_plugins(cfg):
        man = load_json(d / ".claude-plugin" / "plugin.json")
        if man is None:
            add("high", "INVALID_MANIFEST", f"synced plugin {d.name}: plugin.json missing or invalid JSON")
            continue
        sid = f"{d.name}@synced"
        if enabled.get(sid) is False:
            continue
        skills = [s.parent.name for s in d.glob("skills/*/SKILL.md")]
        if d.name in ours_agents and not (d / "agents").is_dir():
            add("high", "AGENT_AS_SKILL", f"{sid} packs agent '{d.name}' as a skill; Claude cannot delegate to it as a subagent",
                "install the openfinance plugins (real agents) and disable this synced copy")
        elif set(skills) & ours_skills:
            add("medium", "DUP_SYNCED_SKILL", f"{sid} duplicates canonical skills {sorted(set(skills) & ours_skills)}",
                "disable with `claude plugin disable " + sid + "` after installing the openfinance plugins")

    # 2. our plugins
    if not have_ours:
        add("info", "NOT_INSTALLED", "no openfinance plugin is installed", "python3 scripts/ofs.py install")
    for pid, recs in installed.items():
        if len(recs) > 1 and len({r.get("scope") for r in recs}) < len(recs):
            add("medium", "DUP_INSTALL", f"{pid} has {len(recs)} install records in the same scope")

    # 3. hooks: several PreToolUse hooks rewriting Bash, and output-replacing plugins
    pre = [h.get("command", "") for e in settings.get("hooks", {}).get("PreToolUse", [])
           if re.search(e.get("matcher", ".*"), "Bash") for h in e.get("hooks", [])]
    for pid, recs in installed.items():
        if not enabled.get(pid):
            continue
        for r in recs:
            ip = Path(r.get("installPath", ""))
            man = load_json(ip / ".claude-plugin" / "plugin.json", {}) or {}
            hfile = man.get("hooks") if isinstance(man.get("hooks"), str) else "./hooks/hooks.json"
            hooks = (load_json(ip / hfile, {}) or {}).get("hooks", {})
            if any(re.search(e.get("matcher", ".*"), "Bash") for e in hooks.get("PreToolUse", [])):
                pre.append(pid)
            if hooks.get("PostToolUse") and "context-mode" in pid:
                add("high", "OUTPUT_REPLACING_HOOK", f"{pid} replaces tool output after execution; errors can be hidden",
                    "keep it disabled for financial projects (see docs/ENVIRONMENT.md)")
    if len(pre) > 1:
        add("medium", "HOOK_CONFLICT", f"{len(pre)} PreToolUse hooks act on Bash: {pre}", "keep a single command rewriter")

    # 4. permissions
    local = load_json(cfg / "settings.local.json", {}) or {}
    for src, s in (("settings.json", settings), ("settings.local.json", local)):
        risky = [a for a in s.get("permissions", {}).get("allow", []) if RISKY_ALLOW.search(a)]
        if risky:
            add("high", "BROAD_ALLOW", f"{src} auto-allows arbitrary execution: {[r[:60] for r in risky]}", "remove these allow rules")

    # 5. MCP servers (~/.claude.json sits beside the config dir)
    cj = load_json(Path(os.environ.get("OFS_CLAUDE_JSON", cfg.parent / ".claude.json")), {}) or {}
    servers = dict(cj.get("mcpServers", {}))
    for proj in cj.get("projects", {}).values():
        servers.update(proj.get("mcpServers", {}))
    for name, s in servers.items():
        blob = json.dumps(s)
        if "postgres" in blob and "restricted" not in " ".join(s.get("args", [])):
            add("high", "MCP_DB_UNRESTRICTED", f"MCP server '{name}' can write to the database", "add --access-mode=restricted")
        url = s.get("url", "")
        if url.startswith("http://") and not re.match(r"http://(127\.0\.0\.1|localhost)", url):
            add("high", "MCP_PLAINTEXT", f"MCP server '{name}' uses plaintext HTTP to {url}")

    # 6. context cost estimate of always-on descriptions (chars/4, rough)
    tok = 0
    for pid in have_ours:
        if enabled.get(pid, True):
            sk, ag = comp[pid.split("@")[0]]
            tok += sum(len(frontmatter((repo / "skills" / s / "SKILL.md").read_text()).get("description", "")) for s in sk) // 4
            tok += sum(len(frontmatter((repo / "subagents" / f"{a}.md").read_text()).get("description", "")) for a in ag) // 4
    add("info", "CONTEXT_ESTIMATE", f"openfinance descriptions ~{tok} tokens always-on (estimate; `claude plugin details` is authoritative)")
    return findings


# ---------------------------------------------------------------- actions
def run(args, dry):
    cmd = [claude_bin(), *args]
    print(("DRY " if dry else "RUN ") + redact(" ".join(cmd)))
    if dry:
        return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout + r.stderr, file=sys.stderr)
        raise SystemExit(f"command failed: {' '.join(cmd)}")
    return 0


def edit_json(path, fn):
    """Atomic read-modify-write of a JSON settings file."""
    path = Path(path)
    d = load_json(path, {}) or {}
    fn(d)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d, indent=2) + "\n")
    os.replace(tmp, path)


class Journal:
    """Backup dir + actions.json rewritten after every completed step, so an interrupted
    run can still be rolled back, and rollback only undoes what this run did."""

    def __init__(self, cfg, profile):
        self.dir = cfg / "backups" / f"openfinance-{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 10**9:09d}"
        self.dir.mkdir(parents=True, mode=0o700)
        if (cfg / "settings.json").exists():  # manual disaster copy only; rollback never restores it wholesale
            shutil.copy2(cfg / "settings.json", self.dir / "settings.json")
        self.data = {"profile": profile, "done": [], "complete": False}
        self.save()

    def save(self):
        (self.dir / "actions.json").write_text(json.dumps(self.data, indent=2))

    def record(self, entry):
        self.data["done"].append(entry)
        self.save()


def lock(cfg):
    import fcntl  # POSIX only; shortcut: no Windows support, add msvcrt locking if needed
    cfg.mkdir(parents=True, exist_ok=True)
    fh = open(cfg / ".openfinance.lock", "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another ofs.py run holds the lock; try again when it finishes")
    return fh


def plan(cfg, profile, source):
    m = marketplace()
    comp = components(m)
    installed = (load_json(cfg / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    # profile None (update): keep the user's current choice, only fix duplicates
    want = [f"openfinance-{p}" for p in PROFILES[profile]] if profile else [p for p in comp if f"{p}@{MARKET}" in installed]
    known = load_json(cfg / "plugins" / "known_marketplaces.json", {}) or {}
    enabled = (load_json(cfg / "settings.json", {}) or {}).get("enabledPlugins", {})
    ours_skills = {s for sk, _ in comp.values() for s in sk}
    ours_agents = {a for _, ag in comp.values() for a in ag}
    steps = []
    if MARKET not in known:
        steps.append(["plugin", "marketplace", "add", str(source)])
    for p in comp:
        pid = f"{p}@{MARKET}"
        if p in want and pid not in installed:
            steps.append(["plugin", "install", pid])
        elif p in want and enabled.get(pid) is False:
            steps.append(["plugin", "enable", pid])
        elif profile and p not in want and pid in installed and enabled.get(pid, True):
            steps.append(["plugin", "disable", pid])
    # legacy duplicates: synced copies of our skills/agents, only when they exist on disk
    for d in synced_plugins(cfg):
        skills = {s.parent.name for s in d.glob("skills/*/SKILL.md")}
        if (d.name in ours_agents or skills & ours_skills) and enabled.get(f"{d.name}@synced") is not False:
            steps.append(["plugin", "disable", f"{d.name}@synced"])
    # personal copies identical to (or a subset of) canonical skills
    moves = []
    for d in sorted((cfg / "skills").glob("*/SKILL.md")):
        n = d.parent.name
        if n in ours_skills and not (set(tree_files(d.parent).items()) - set(tree_files(REPO / "skills" / n).items())):
            moves.append(n)
    return steps, moves


def install(profile, source, dry):
    if dry:
        return _install(profile, source, dry)
    with lock(config_dir()):  # closing the file releases the lock even on failure
        return _install(profile, source, dry)


def _install(profile, source, dry):
    cfg = config_dir()
    steps, moves = plan(cfg, profile, source)
    if not steps and not moves:
        print("nothing to do: already consistent for profile", profile or "current")
        return
    j = None if dry else Journal(cfg, profile)
    for s in steps:
        before = (load_json(cfg / "settings.json", {}) or {}).get("enabledPlugins", {}).get(s[-1])
        run(s, dry)
        if j:
            after = (load_json(cfg / "settings.json", {}) or {}).get("enabledPlugins", {}).get(s[-1])
            j.record({"cmd": s, "file": str(cfg / "settings.json"), "key": s[-1], "prev": before, "new": after})
    for n in moves:
        print(("DRY " if dry else "") + f"archive ~/.claude/skills/{n} -> {j.dir if j else '<backup>'}/skills/{n}")
        if j:
            (j.dir / "skills").mkdir(exist_ok=True)
            shutil.move(str(cfg / "skills" / n), str(j.dir / "skills" / n))
            j.record({"move": n})
    if j:
        j.data["complete"] = True
        j.save()
        print("backup:", redact(str(j.dir)), "\nrestart Claude Code or run /reload-plugins, then: python3 scripts/ofs.py verify")


def undo_key(entry):
    """Put a settings key back only if it still holds the value we wrote."""
    path, key = Path(entry["file"]), entry["key"]
    cur = (load_json(path, {}) or {}).get("enabledPlugins", {}).get(key)
    if cur != entry["new"]:
        print(f"skip {key}: changed since install ({entry['new']} -> {cur}), keeping current value")
        return

    def put(d):
        ep = d.setdefault("enabledPlugins", {})
        ep.pop(key, None) if entry["prev"] is None else ep.__setitem__(key, entry["prev"])
    edit_json(path, put)


def rollback(path):
    with lock(config_dir()):  # closing the file releases the lock even on failure
        return _rollback(path)


def _rollback(path):
    cfg = config_dir()
    journals = sorted(p.parent for p in (cfg / "backups").glob("openfinance-*/actions.json"))
    b = Path(path) if path else (journals[-1] if journals else None)
    if not b or not (b / "actions.json").exists():
        raise SystemExit("no openfinance backup found")
    data = json.loads((b / "actions.json").read_text())
    installed = (load_json(cfg / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {})
    for e in reversed(data["done"]):
        if "move" in e:
            n = e["move"]
            if (b / "skills" / n).exists() and not (cfg / "skills" / n).exists():
                shutil.move(str(b / "skills" / n), str(cfg / "skills" / n))
            elif (cfg / "skills" / n).exists():
                print(f"skip skill {n}: a newer copy exists, archive kept in backup")
        elif e["cmd"][1] == "install":
            if e["key"] in installed:
                run(["plugin", "uninstall", e["key"]], False)
        elif e["cmd"][1] == "marketplace":
            run(["plugin", "marketplace", "remove", MARKET], False)
        elif "key" in e:  # enable/disable and profile keys
            undo_key(e)
    (b / "actions.json").rename(b / "actions.rolled-back.json")  # a second rollback picks the previous run
    print("rolled back", redact(str(b)))


def set_profile(profile, project):
    with lock(config_dir()):  # closing the file releases the lock even on failure
        return _set_profile(profile, project)


def _set_profile(profile, project):
    cfg = config_dir()
    target = Path(project) / ".claude" / "settings.local.json" if project else cfg / "settings.json"
    j = Journal(cfg, profile)
    cur = (load_json(target, {}) or {}).get("enabledPlugins", {})
    for p in PROFILES["all"]:
        key, new = f"openfinance-{p}@{MARKET}", p in PROFILES[profile]
        if cur.get(key) != new:
            edit_json(target, lambda d: d.setdefault("enabledPlugins", {}).__setitem__(key, new))
            j.record({"cmd": ["profile", "set", profile], "file": str(target), "key": key, "prev": cur.get(key), "new": new})
    j.data["complete"] = True
    j.save()
    print(f"profile {profile} written to {redact(str(target))}")


def verify():
    findings = diagnose()
    bad = [f for f in findings if f["code"] in ("NOT_INSTALLED", "AGENT_AS_SKILL", "DUP_SYNCED_SKILL", "DUP_PERSONAL_SKILL", "INVALID_MANIFEST", "DUP_INSTALL")]
    report(findings)
    if bad:
        raise SystemExit(f"verify failed: {len(bad)} installation finding(s)")
    print("verify ok")


def redact(text):
    """Keep reports shareable: no home path, no URL credentials, no long command bodies."""
    text = text.replace(str(Path.home()), "~")
    text = re.sub(r"(://[^:/@\s\"']+):[^@\s\"']+@", r"\1:***@", text)
    return re.sub(r"(?i)((?:password|passwd|token|secret|api[_-]?key)[=:]\s*)[^\s,'\"]+", r"\1***", text)


def report(findings, as_json=False):
    findings = [{k: redact(v) for k, v in f.items()} for f in findings]
    if as_json:
        print(json.dumps(findings, indent=2))
        return
    for f in findings:
        print(f"[{f['severity']:6}] {f['code']}: {f['detail']}" + (f"\n         fix: {f['fix']}" if f["fix"] else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["diagnose", "dry-run", "install", "update", "repair", "verify", "rollback", "profile"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--profile", default="all", choices=PROFILES)
    ap.add_argument("--source", default=str(REPO), help="marketplace source: local path or owner/repo#ref")
    ap.add_argument("--project")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "diagnose":
        report(diagnose(), a.json)
    elif a.mode in ("dry-run", "install", "repair"):
        install(a.profile, a.source, a.mode == "dry-run")
    elif a.mode == "update":
        run(["plugin", "marketplace", "update", MARKET], False)
        for pid in (load_json(config_dir() / "plugins" / "installed_plugins.json", {}) or {}).get("plugins", {}):
            if pid.endswith("@" + MARKET):
                run(["plugin", "update", pid], False)
        install(None, a.source, False)  # re-applies dedup if a sync re-created copies
    elif a.mode == "verify":
        verify()
    elif a.mode == "rollback":
        rollback(a.arg)
    elif a.mode == "profile":
        if a.arg not in PROFILES:
            raise SystemExit(f"profile must be one of {list(PROFILES)}")
        set_profile(a.arg, a.project)


if __name__ == "__main__":
    main()
