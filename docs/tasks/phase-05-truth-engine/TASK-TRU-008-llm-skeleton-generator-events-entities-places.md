# TASK-TRU-008: LLM skeleton generator (events, entities, places)

Status: COMPLETED
Priority: MEDIUM
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Generate structured truth skeletons from parameters with bounded regeneration.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-HAR-006](../phase-06-agent-harness/TASK-HAR-006-structured-output-engine-with-repair-loop.md), [TASK-TRU-004](../phase-05-truth-engine/TASK-TRU-004-timeline-and-world-validators.md)

## Implementation Steps
1. Prompt + schema for skeleton
2. Validate with TRU-004; regenerate up to N times
3. Record seeds/model versions

## Expected Files / Modules
backend/yourguilty/truth/generate/skeleton.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [x] Generated skeletons pass deterministic checks or fail cleanly
- [x] Seeded runs reproducible via cassettes

## Testing Requirements
Cassette-based tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
Implemented `generate_truth_skeleton` using `StructuredOutputEngine` with bounded regeneration gated by TRU-004 deterministic timeline/world validation.

- **Files changed:** `backend/yourguilty/truth/generate/skeleton.py`, `backend/yourguilty/truth/generate/__init__.py`, `backend/tests/test_truth_generate.py`.
- **Verification:** `ruff check .` passed · `lint-imports --no-cache` `7 kept, 0 broken` · `pytest` (Phase 05 suite) → `41 passed, 1 skipped in 2.75s`.
- **Deviations:** None.
- **Open issues:** None.
