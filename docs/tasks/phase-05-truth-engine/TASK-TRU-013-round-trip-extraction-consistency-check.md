# TASK-TRU-013: Round-trip extraction consistency check

Status: COMPLETED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Extract claims from rendered documents and match to truth facts.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-011](../phase-05-truth-engine/TASK-TRU-011-evidence-renderers-from-facts.md), [TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md)

## Implementation Steps
1. Claim extraction on rendered artifacts
2. Match to fact ids
3. Report unmatched claims as generation bugs

## Expected Files / Modules
backend/yourguilty/truth/validators/roundtrip.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Injected fabricated sentence is flagged

## Testing Requirements
Mutation test. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented `check_roundtrip_consistency` matching rendered factual sentences back to known `TrueEvent` IDs (directly or via `StructuredOutputEngine` claim extraction) and flagging unmatched fabricated claims.

- **Files changed:** `backend/yourguilty/truth/validators/roundtrip.py`, `backend/yourguilty/truth/validators/__init__.py`, `backend/tests/test_truth_pipeline.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** Uses `TYPE_CHECKING` guard for `RenderedArtifact` to avoid circular import between `validators` and `generate`.
- **Open issues:** None.
