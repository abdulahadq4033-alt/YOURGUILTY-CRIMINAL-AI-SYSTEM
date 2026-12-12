# TASK-TRU-003: Hand-authored golden case (data files)

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: LARGE

## Objective
Author a complete fictional case: 3 witnesses, 1 suspect, ~8 documents, 2 images, 3 planted contradictions, 1 misleading timestamp, belief-vs-truth examples.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-001](../phase-05-truth-engine/TASK-TRU-001-case-bundle-and-truth-package-schemas.md)

## Implementation Steps
1. Write truth, timeline, beliefs, evidence origins, contradictions
2. Render evidence documents/images from facts
3. Define initial distribution and labels

## Expected Files / Modules
cases/golden_001/{bundle,truth,labels}
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Files conform to schemas
- [ ] Every evidence item has origin events
- [ ] Planted contradictions documented in truth only

## Testing Requirements
Validated by TRU-004/005 once available. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
