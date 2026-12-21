# Claude Code plugins

```
/plugin marketplace add Geovannyht86/openfinance-skills
/plugin install openfinance-finance@openfinance-skills
/plugin install openfinance-web@openfinance-skills
/plugin install openfinance-business@openfinance-skills
/plugin install openfinance-engineering@openfinance-skills
```

Until the branch is merged, add `#env-001/installation-consolidation` to the marketplace source.
Prefer `python3 scripts/ofs.py install`, which also backs up settings and removes legacy duplicates.
See [ENVIRONMENT.md](ENVIRONMENT.md) for profiles, rollback and the AI Environment Doctor.

The plugins declare no hooks, MCP servers or executables. Skills are namespaced, for example
`/openfinance-finance:financial-audit`; subagents appear as `openfinance-finance:open-cfo`.
These skills do not constitute financial or legal certification.
