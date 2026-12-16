---
name: Hidden Truth Isolation
description: Use when touching truth modules, credentials/configuration, import boundaries, evaluation/admin access, logs, prompts, checkpoints, or canary tests to preserve Hidden Truth isolation (INV-03, ADR-006).
---

# Hidden Truth Isolation

## Non-negotiable boundary
- Hidden Truth lives in the separate `truth` PostgreSQL schema owned by the protected truth package; the application role and agent runtime have no privileges or DB credential to it (never expose `TRUTH_DATABASE_URL` to runtime config, agents, logs, or tools).
- Only `yourguilty.truth`, `yourguilty.api.admin` (case creation integration), and `yourguilty.evaluation` may import `yourguilty.truth`. Agents, harness, governance, orchestration, `case_intelligence`, general API routes, and `domain` must not import it or truth ORM models.
- Truth data never enters Qdrant collections, embeddings, prompts, tool outputs, logs/traces, trial events, memories, shared LangGraph state/checkpoints, or any agent-visible artifact.
- Evaluation uses a dedicated read-only role (`readonly_eval`) against the dedicated YOURGUILTY database only. Truth persistence/creation uses its own protected role and never the eval or app runtime credentials.
- Case creation calls into truth only through the documented admin boundary and returns non-truth outputs (public case metadata/seed artifacts) to the rest of the system.

## Canary and verification duties
- Preserve `CNR-<hex>` canary generation/checks in truth-only fields and principal-private evidence. Tests must scan other principals' prompts, outputs, events, memories, logs, and checkpoints for leaks.
- Do not bypass or weaken import-linter rules or boundary tests. If adding code near the boundary, confirm imports and credential use explicitly.
- When a change touches a security boundary, present the plan and await approval before editing.

## Checks (from `backend`)
- `.\.venv\Scripts\lint-imports.exe` — 0 broken contracts.
- `.\.venv\Scripts\python.exe -m pytest -q -k "boundary or canary or import or truth or permission"` then the full suite.
- Inspect `backend/.importlinter`, `backend/yourguilty/truth/`, `backend/yourguilty/api/admin/`, and boundary tests for new alternate-access paths.

## Common failure modes
- Importing truth models or helpers from API, retrieval, tests fixtures used by runtime, or "temporary" utility modules.
- Reading `TRUTH_DATABASE_URL` inside settings/dependencies shared with app routes or passing truth credentials to MCP/database tools.
- Logging or serializing truth objects into error details, tracebacks, test artifacts, or checkpoints.
- Treating `readonly_eval` as a general admin role or reusing credentials from EMR/unrelated databases.
