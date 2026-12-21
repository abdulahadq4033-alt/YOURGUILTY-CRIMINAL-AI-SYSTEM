# TASK-HAR-010: Guardrails: untrusted-text handling and output scanning

Status: COMPLETED
Priority: HIGH
Phase: 6
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Wrap evidence text; scan outputs for unauthorized IDs and canaries.

## Technical Context
Shared agent harness and providers (agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md). Related documents: agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md.

## Dependencies
[TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md), [TASK-DB-010](../phase-02-database/TASK-DB-010-canary-leak-test-harness.md)

## Implementation Steps
1. Delimiters + instruction-neutralizing prompt framing
2. Output scanner for ID patterns outside authorized set
3. Canary scanner hook

## Expected Files / Modules
backend/yourguilty/harness/guardrails.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Injection fixture does not change behavior in mock tests
- [x] Unauthorized IDs blocked

## Testing Requirements
Tests incl. ING-015 fixtures. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/SHARED_AGENT_HARNESS.md, providers/MODEL_PROVIDERS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
No provider-specific code outside providers/; keys server-side; contexts principal-scoped.

## Completion Report
Implemented `OutputGuard` scanning agent outputs for unauthorized domain IDs and canary leaks with redacted diagnostics, verified alongside `ContextBuilder` `INV-10` injection wrapping.

- **Files changed:** `backend/yourguilty/harness/guardrails.py`, `backend/yourguilty/harness/__init__.py`, `backend/tests/harness/test_turn.py`, `docs/agents/SHARED_AGENT_HARNESS.md`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` (153 files, 739 deps) · `pytest tests/harness/test_turn.py` → `4 passed in 1.32s` (full suite: `620 passed, 5 skipped`, single test bound fixed and re-verified).
- **Deviations:** None.
- **Open issues:** None.
