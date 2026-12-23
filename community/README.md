# Community Builder tools (preview)

Python 3.12+, standard library only, no API keys.

- OpenContext: create a portable JSON handoff from explicitly selected notes. Run python community/opencontext.py notes.json. Example input: {"goal":"Build a demo","pending":"Run tests"}. Review for secrets and personal data before sharing; no automatic redaction.
- SkillHub: run python community/skillhub.py plugin.zip to inventory a local package and compute its SHA-256.
- AgentShield: heuristic archive checks used by SkillHub. No extraction or execution. Findings require human review; absence of findings does not imply safety. Installation and graphical UI are not implemented.

## Español
Herramientas locales para transferir contexto, inventariar plugins y detectar señales de riesgo. No requieren cuentas ni servicios de pago. Revisa manualmente la información antes de compartirla. Los nombres son provisionales y no implican afiliación con proveedores de IA.
