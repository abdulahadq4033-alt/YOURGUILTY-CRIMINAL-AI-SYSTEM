# TASK-HAR-008: Scoped memory manager

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Per-principal memory with labels.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-DB-002](../phase-02-database/TASK-DB-002-core-tables-users-cases-characters-agents.md), [TASK-DB-008](../phase-02-database/TASK-DB-008-permissionservice-core.md)

## Implementation Steps
1. CRUD with label inheritance
2. Prohibit cross-principal reads
3. Summarization writes inherit labels

## Expected Files / Modules
backend/yourguilty/harness/memory.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Summaries labeled by sources
- [x] No cross-principal access path

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented per-principal `ScopedMemoryManager` with `INV-05` `AccessLabel.restrict` inheritance on writes/summaries and uniform empty/`None` denial on cross-principal reads.

- **Files changed:** `backend/yourguilty/harness/memory.py`, `backend/yourguilty/harness/__init__.py`, `backend/tests/test_harness_context_memory_tools.py`, `docs/agents/SHARED_AGENT_HARNESS.md`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` (150 files, 709 deps) · `pytest tests/test_harness_context_memory_tools.py` (with harness/provider suite) passed.
- **Deviations:** In-memory store implementation for MVP harness; durable DB-backed storage remains future work if required.
- **Open issues:** None.
