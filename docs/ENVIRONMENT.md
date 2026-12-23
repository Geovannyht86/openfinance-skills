# Installation architecture and AI Environment Doctor

## One source, four plugins

`skills/` and `subagents/` are the only copies. `.claude-plugin/marketplace.json` splits
them into four disjoint plugins with `source: "./"` and explicit `skills`/`agents` lists,
so nothing is duplicated on disk or in context:

| Plugin | Skills | Subagents |
|---|---|---|
| `openfinance-finance` | 11 | open-auditor, open-cfo, open-risk |
| `openfinance-web` | 25 | 8 `web-*` agents |
| `openfinance-business` | 5 | open-business, open-entrepreneur, open-legal, open-research |
| `openfinance-engineering` | 10 | open-cto, open-security |

Agents live in `subagents/`, not `agents/`: Claude Code always scans a plugin's default
`agents/` folder in addition to the entry's list, which loaded all 17 agents in every plugin.

Each agent declares least-privilege `tools` and `model: sonnet`. The seven reviewers
(auditor, security, architect, web security, privacy, release, incident) have no Bash, so
read-only does not depend on permission prompts; Claude Code then gives them Grep and Glob.
Bash remains only for builders (cto, platform, qa) and for cfo/risk, which need Decimal
calculations and are instructed never to write files. All 17 agents were delegated to in fresh
sessions: each reported exactly the tools in its file and the skills its instructions name,
running on Sonnet.

## Install (Claude Code)

```sh
git clone https://github.com/Geovannyht86/openfinance-skills && cd openfinance-skills
python3 scripts/ofs.py diagnose            # read-only report
python3 scripts/ofs.py dry-run             # what install would do
python3 scripts/ofs.py install [--profile finance|web|business|oss|minimal|all]
python3 scripts/ofs.py verify
```

`--source owner/repo#ref` installs from GitHub instead of the local clone. The installer only
calls the official `claude plugin` CLI. Before changing anything it copies `settings.json` and the
plugin records to `~/.claude/backups/openfinance-<timestamp>/` with an `actions.json` log.
It is idempotent: a second run reports `nothing to do`.

It also consolidates legacy copies:
- `~/.claude/skills/<name>` identical to (or a subset of) a canonical skill is moved to the backup.
  A copy with extra local files is never moved; `diagnose` reports it as `DIVERGENT_PERSONAL_SKILL`.
- Plugins synced from claude.ai that duplicate a canonical skill, or pack an agent as a skill,
  are disabled with `claude plugin disable <name>@synced` (the documented per-plugin switch).
  Only plugins that exist on disk are touched. `update` re-applies this if a sync re-enables one.

`update` refreshes the marketplace and plugins, keeps the current profile and re-applies
deduplication. Bump `version` in `marketplace.json` for installed copies to change.

Every run writes `actions.json` after each completed step. `rollback [dir]` undoes only those
steps, newest first, and only where the value is still the one the run wrote: a key you changed
later, or a skill you restored yourself, is kept and reported. `settings.json` is never restored
wholesale. A lock file refuses concurrent runs; an interrupted run can be completed with `repair`
or undone with `rollback`. Output replaces the home directory with `~` and masks credentials.

## Profiles

Profiles are `enabledPlugins` values, the supported per-project switch. No dynamic loading.

| Profile | Plugins |
|---|---|
| finance | finance + engineering |
| web | web + engineering |
| business | business |
| oss | engineering |
| minimal | none |
| all | all four |

`python3 scripts/ofs.py profile web --project ~/code/site` writes the project's
`.claude/settings.local.json` (not committed). Without `--project` it changes user settings.

## Claude.ai, Desktop and Cowork

`python3 scripts/package.py` generates `dist/openfinance.zip` (all 51 skills and 17 agents,
one upload for Desktop and Cowork) and the alternative `dist/openfinance-<area>.zip` from the same marketplace
entries plus `dist/SHA256SUMS`. Builds are reproducible. Upload with claude.ai > Customize >
Plugins > Upload plugin. Per Anthropic's platform table: Chat loads skills and ignores agents;
Cowork and Claude Code load both. A local install with the same plugin name takes precedence over
the synced copy in Claude Code, so both can coexist without duplication.

Uploading a single agent file as a skill (the earlier approach) gives a skill, never a subagent.

## AI Environment Doctor (`diagnose`)

Local and read-only, no network or telemetry. Findings:

| Code | Meaning |
|---|---|
| DUP_PERSONAL_SKILL / DIVERGENT_PERSONAL_SKILL | personal copy of a canonical skill |
| DUP_SYNCED_SKILL / AGENT_AS_SKILL | synced plugin duplicating a skill or packing an agent as a skill |
| INVALID_MANIFEST, DUP_INSTALL, NOT_INSTALLED | broken or missing installs |
| HOOK_CONFLICT | more than one PreToolUse hook rewriting Bash |
| OUTPUT_REPLACING_HOOK | an enabled plugin replaces tool output (can hide errors) |
| BROAD_ALLOW | allow rules that auto-approve arbitrary execution |
| MCP_DB_UNRESTRICTED / MCP_PLAINTEXT | writable database MCP, plaintext remote MCP |
| CONTEXT_ESTIMATE | rough always-on token cost; `claude plugin details` is authoritative |

Measured always-on cost (`claude plugin details`, Claude Code 2.1.353): finance ~583,
web ~819, business ~186, engineering ~325 tokens.

## Context Mode 2.2.23 audit (keep disabled for financial work)

Audited the installed code, not the README. Integrity: 38/38 files match its own SHA256SUMS
(self-attested). Bundled, no npm dependencies.

- It never auto-approves in Claude Code (`allow` emits nothing); it can `deny` or `ask`.
- PostToolUse replaces tool output (`updatedToolOutput`). Synthetic test: 3,000 lines with one
  `ERROR: ledger invariant violated` at line 1,777 were replaced by the last line plus a search
  pointer. The model saw no error.
- The full output, including a synthetic secret, was stored unredacted in a SQLite file under
  its data dir with mode 0644. Retention is not bounded by default.
- Its PreToolUse matcher includes Bash, so it would stack with RTK's Bash rewriter.

Re-test with a newer version before enabling, only per project, never for ledgers or production logs.

## PostgreSQL MCP least privilege

`docs/postgres-readonly.sql` creates `ofs_readonly`: SELECT only, read-only default transactions,
timeouts, no PUBLIC changes. `tests/test_postgres_readonly.sh` applies it to a throwaway cluster
and proves that writes fail on privileges alone (`BEGIN READ WRITE` still gets `permission denied`),
and that COPY TO PROGRAM, file reads and role changes are refused. Pair it with the MCP server's
`--access-mode=restricted`.

## Graphify

`graphify update .` builds a code-only graph without an LLM (460 nodes; no private paths found).
It is not committed: it is regenerated in seconds and would go stale.
