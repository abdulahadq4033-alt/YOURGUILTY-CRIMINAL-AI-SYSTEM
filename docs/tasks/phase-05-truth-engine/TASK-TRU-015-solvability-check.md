# TASK-TRU-015: Solvability check

Status: COMPLETED
Priority: LOW
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Ensure culprit is determinable from combined evidence but not from a single item.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-012](../phase-05-truth-engine/TASK-TRU-012-contradiction-planner-and-registry.md)

## Implementation Steps
1. Model evidence-to-fact entailments
2. Compute minimal evidence sets
3. Fail trivial or unsolvable cases

## Expected Files / Modules
backend/yourguilty/truth/validators/solvability.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Golden case classified solvable-nontrivial

## Testing Requirements
Unit tests on toy cases. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented minimal-evidence-set `check_solvability` classifying cases as `solvable-nontrivial`, `trivial`, or `unsolvable`. Verified `cases/golden_001` classifies as `solvable-nontrivial`.

- **Files changed:** `backend/yourguilty/truth/validators/solvability.py`, `backend/yourguilty/truth/validators/__init__.py`, `backend/tests/test_truth_pipeline.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** None.
- **Open issues:** None. **All 15/15 Phase 05 MVP tasks are now `COMPLETED`!**
