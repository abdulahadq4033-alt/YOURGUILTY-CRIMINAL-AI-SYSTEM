# TASK-TRU-009: Character profile and perception-filter generator

Status: COMPLETED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Create characters and who-perceived-what rules; mistake model.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-008](../phase-05-truth-engine/TASK-TRU-008-llm-skeleton-generator-events-entities-places.md), [TASK-TRU-005](../phase-05-truth-engine/TASK-TRU-005-reference-integrity-and-perception-feasibility-validators.md)

## Implementation Steps
1. Profile generator
2. Deterministic perception filter
3. Mistake model with recorded distortions

## Expected Files / Modules
backend/yourguilty/truth/generate/characters.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Each belief traces to a perceivable event
- [x] Mistakes recorded as mistaken with exact distortion

## Testing Requirements
Property tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented deterministic perception filter (`event_perceivable_by`) and seeded mistake model (`derive_beliefs_with_mistakes`) recording exact `distortion_note` on mistaken beliefs and tracing every non-fabricated belief to perceivable events.

- **Files changed:** `backend/yourguilty/truth/generate/characters.py`, `backend/yourguilty/truth/generate/__init__.py`, `backend/tests/test_truth_generate.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** None.
- **Open issues:** None.
