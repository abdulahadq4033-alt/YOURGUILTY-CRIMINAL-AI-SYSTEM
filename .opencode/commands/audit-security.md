---
description: Read-only security audit against YOURGUILTY invariants, permissions, truth isolation, evidence safety and secrets
---

Perform a read-only security audit of `$ARGUMENTS` (default: current working tree changes and related code/config). Delegate to the `security-auditor` subagent when useful, and do not modify files.

Check `docs/governance/SECURITY_POLICIES.md` INV-01 through INV-13, including: Hidden Truth import/credential isolation; authorization before content reaches model context; row-level re-checks and principal/state-version cache scoping; uniform unauthorized/missing responses; backend-governed actions; immutable evidence, upload gate, quarantine, parser limits and untrusted-text handling; secret redaction and absence of credentials in tracked files/config/logs/commits; and safe MCP/Git configuration.

Run relevant boundary, permission, canary, logging and evidence tests where feasible. Report findings ordered by severity with `path:line`, concrete evidence, impact, and recommended fix, plus checks confirmed passing. Never print secret values or claim a check passed without testing it.
