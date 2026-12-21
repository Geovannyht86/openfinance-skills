# Reference review (2026-12-21)

Only what was actually fetched is listed as consulted. Statuses in
`skills/colombia-business-start/references/colombia-sas.json` were left unchanged; none claims
full verification (`text_checked_partial`, `pending_review`, `pending_primary_source_review`).

| Source | Result |
|---|---|
| Ley 1258 de 2008, Función Pública gestor normativo (norma 34130) | Consulted. Art. 1: an SAS may be formed by one or more natural or legal persons, liable up to their contributions. Art. 5: private document registered in the Registro Mercantil of the domicile's chamber of commerce, stating shareholders, name with "S.A.S.", domicile, term, activities, capital and administration. Supports rules `form`, `activity`, `capital`, `statutes`, `registration`. Amendments to arts. 1 and 5 were not checked. The site's TLS chain fails in some clients; it loads with the macOS trust store. |
| vui.gov.co creación de empresa | Consulted. Lists available name ("denominación o razón social disponible"), RUT via RUES, DIAN validation and NIT assignment, and approximate costs. Supports `name` and `tax` as tasks; it is not a legal basis for them. Its cost text is ambiguous ("medio 1 SMDLV"), so no amount should be quoted. |
| vue.gov.co creación de empresa | Consulted. Chamber-of-commerce online registration; fees only through the linked "preliquidador de registro mercantil". Supports `registration` and `fees` as tasks. |
| Secretaría del Senado copy of Ley 1258 | Not reachable (timeout); not used. |
| Technical links (agentskills.io, MCP SDK, gitignore templates, Apache License) | Not re-checked; they are not legal or financial claims. |

Financial logic (amortization, decimal handling) is checked by tests, not by external sources.
Re-review before relying on the checklist: `review_interval_days` is 30.
