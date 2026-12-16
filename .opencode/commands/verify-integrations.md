---
description: Verify OpenCode MCP servers, repository/git setup, and backend/frontend integration health without exposing secrets
---

Verify YOURGUILTY development integrations for `$ARGUMENTS` (default: full environment).

Check:
- Git remote, branch, status, recent commits, and that unrelated work (such as `tools/pixel-studio`) is preserved.
- OpenCode v2 configuration validity (`opencode.json`), discovered agents/commands/skills under `.opencode/`, and MCP server status via `opencode mcp list`.
- Actual connectivity for Context7 (documentation lookup), GitHub (repository metadata where safe), Sequential Thinking (tool call), Playwright (browser initialization/operation), and PostgreSQL Toolbox (`readonly_eval` connectivity/read-only query) without printing any credential or token value.
- Backend health/tests and any existing frontend build/test integration when feasible.

Report each integration as verified or failed with exact evidence and any stale-environment or credential issue (for example a token that must be rotated), without printing secrets. Do not change unrelated configurations or run mutating database commands.
