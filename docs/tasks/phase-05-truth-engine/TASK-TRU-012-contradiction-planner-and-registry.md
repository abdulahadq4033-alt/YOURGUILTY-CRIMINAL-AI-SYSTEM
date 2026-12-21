# TASK-TRU-012: Contradiction planner and registry

Status: COMPLETED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Plant intended contradictions with resolution paths.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-010](../phase-05-truth-engine/TASK-TRU-010-witness-and-suspect-knowledge-generation-with-honesty-profil.md), [TASK-TRU-011](../phase-05-truth-engine/TASK-TRU-011-evidence-renderers-from-facts.md)

## Implementation Steps
1. Planner selects belief/evidence pairs
2. Registry in truth store
3. Ensure resolvable_by evidence exists

## Expected Files / Modules
backend/yourguilty/truth/generate/contradictions.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] No unplanned contradictions detected by validators

## Testing Requirements
Validator regression tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented `plan_contradictions`, `verify_contradiction_resolutions`, and `ContradictionPlanError` ensuring every planted contradiction resolves via authentic backing evidence.

- **Files changed:** `backend/yourguilty/truth/generate/contradictions.py`, `backend/yourguilty/truth/generate/__init__.py`, `backend/tests/test_truth_pipeline.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** None.
- **Open issues:** None.
