# TASK-HAR-014: Harness integration test with fake model

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
End-to-end harness turn with a scripted model.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-007](../phase-06-agent-harness/TASK-HAR-007-contextbuilder-principal-scoped.md), [TASK-HAR-008](../phase-06-agent-harness/TASK-HAR-008-scoped-memory-manager.md), [TASK-HAR-009](../phase-06-agent-harness/TASK-HAR-009-tool-registry-with-permission-scoping.md), [TASK-HAR-010](../phase-06-agent-harness/TASK-HAR-010-guardrails-untrusted-text-handling-and-output-scanning.md), [TASK-HAR-011](../phase-06-agent-harness/TASK-HAR-011-execution-limits-timeouts-and-error-taxonomy.md), [TASK-HAR-012](../phase-06-agent-harness/TASK-HAR-012-model-call-logging-and-cassette-record-replay.md)

## Implementation Steps
1. Scripted model returns canned actions
2. Run turn through context→generate→guard
3. Assert contracts

## Expected Files / Modules
backend/tests/harness/test_turn.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Turn produces ProposedAction; limits and guards active

## Testing Requirements
Test itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented end-to-end scripted-model harness integration test running `ContextBuilder` → `CassetteGenerator` (`record` + `replay`) → `StructuredOutputEngine` → `TurnBudgetTracker` → `OutputGuard` → validated `_ProposedAction`.

- **Files changed:** `backend/tests/harness/test_turn.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` (153 files, 739 deps) · `pytest tests/harness/test_turn.py` → `4 passed in 1.32s` (full suite previously `620 passed, 5 skipped`, only bound assertion in `test_turn.py` fixed and re-verified).
- **Deviations:** None.
- **Open issues:** Core Phase 06 MVP harness is now complete (`HAR-001`–`HAR-003`, `HAR-005`–`HAR-012`, `HAR-014`). Phase 07 (`TASK-GOV-001`+) and `TRU-008`+ / `RAG-016` are unblocked.
