# TASK-HAR-011: Execution limits, timeouts and error taxonomy

Status: COMPLETED
Priority: MEDIUM
Phase: 6
Scope: MVP
Estimated Complexity: SMALL

## Objective
Budgets for tokens/calls/time; typed errors.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md)

## Implementation Steps
1. Implement limit enforcement
2. Typed exceptions
3. Mapping to orchestrator signals

## Expected Files / Modules
backend/yourguilty/harness/limits.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Limits enforced and reported

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented `TurnBudgetTracker`, `HarnessLimitExceededError`, `ErrorDisposition`, and deterministic `map_error_to_signal` (`retry` / `pass` / `escalate`) mapping.

- **Files changed:** `backend/yourguilty/harness/limits.py`, `backend/yourguilty/harness/__init__.py`, `backend/tests/harness/test_turn.py`, `docs/agents/SHARED_AGENT_HARNESS.md`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` (153 files, 739 deps) · `pytest tests/harness/test_turn.py` → `4 passed in 1.32s`.
- **Deviations:** None.
- **Open issues:** None.
