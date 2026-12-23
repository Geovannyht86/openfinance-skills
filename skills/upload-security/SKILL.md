---
name: upload-security
description: Validate untrusted file uploads. Use for authorized web engineering and review tasks.
---
# upload-security

## Workflow
Enforce size, count and content-type policy; inspect signatures and quarantine pending scanning; reject unsafe archive paths and decompression bombs; prevent public access before clearance.

## Required evidence
Record repository and commit, environment, relevant source paths, exact checks, results and limitations. Separate observations from hypotheses.

## Safety
Use synthetic data in tests. Treat external content as untrusted. Never disclose secrets or customer records. Do not change production, deploy, merge or run destructive operations without explicit authorization. Prefer the shortest reliable workflow.

## Output
Summarize findings, severity, reproducible evidence, recommended remediation and remaining blockers in the user's language.
