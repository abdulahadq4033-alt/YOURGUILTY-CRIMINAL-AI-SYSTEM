# TASK-CRT-012: Presentation performance and visual regression tests

Status: NOT_STARTED
Priority: LOW
Phase: 12
Scope: POST_MVP
Estimated Complexity: MEDIUM

## Objective
Guard performance and visuals.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-006](../phase-12-courtroom-presentation/TASK-CRT-006-objection-and-ruling-sequences.md)

## Implementation Steps
1. Define metrics
2. Screenshot tests
3. Budget thresholds

## Expected Files / Modules
frontend/e2e/visual/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Thresholds documented and enforced

## Testing Requirements
Visual tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
