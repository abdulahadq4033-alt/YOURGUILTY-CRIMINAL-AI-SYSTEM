# TASK-TRU-004: Timeline and world validators

Status: NOT_STARTED
Priority: HIGH
Phase: 5
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Deterministic checks: time ordering, travel feasibility, alibi overlaps.

## Technical Context
Truth Engine (truth_engine/*.md). Related documents: truth_engine/*.md.

## Dependencies
[TASK-TRU-001](../phase-05-truth-engine/TASK-TRU-001-case-bundle-and-truth-package-schemas.md)

## Implementation Steps
1. Implement validators
2. Provide machine-readable reports
3. Add property tests

## Expected Files / Modules
backend/yourguilty/truth/validators/timeline.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Detects injected impossible timelines
- [ ] No false positives on golden case

## Testing Requirements
Property tests with generated worlds. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update truth_engine/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Hidden Truth must stay isolated; LLM validation is advisory only.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
