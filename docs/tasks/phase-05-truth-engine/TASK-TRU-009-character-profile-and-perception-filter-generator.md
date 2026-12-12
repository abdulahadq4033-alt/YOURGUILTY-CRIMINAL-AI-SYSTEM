# TASK-TRU-009: Character profile and perception-filter generator

Status: NOT_STARTED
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
- [ ] Each belief traces to a perceivable event
- [ ] Mistakes recorded as mistaken with exact distortion

## Testing Requirements
Property tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
