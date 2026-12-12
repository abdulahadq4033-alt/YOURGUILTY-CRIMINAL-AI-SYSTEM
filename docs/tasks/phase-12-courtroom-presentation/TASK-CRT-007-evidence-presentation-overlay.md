# TASK-CRT-007: Evidence presentation overlay

Status: NOT_STARTED
Priority: MEDIUM
Phase: 12
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Show exhibit during presentation.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-004](../phase-12-courtroom-presentation/TASK-CRT-004-dialogue-box.md), [TASK-FE-004](../phase-11-frontend/TASK-FE-004-evidence-viewer.md)

## Implementation Steps
1. Overlay with zoom to locator
2. Admission indicator
3. Return to scene

## Expected Files / Modules
frontend/src/courtroom/evidence/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Overlay respects admission status from events

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
