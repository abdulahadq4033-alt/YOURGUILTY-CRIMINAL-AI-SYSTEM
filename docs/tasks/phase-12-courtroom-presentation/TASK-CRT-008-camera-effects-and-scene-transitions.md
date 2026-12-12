# TASK-CRT-008: Camera effects and scene transitions

Status: NOT_STARTED
Priority: LOW
Phase: 12
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Focus, wide, shake, fades.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-003](../phase-12-courtroom-presentation/TASK-CRT-003-scene-and-sprite-system-with-placeholder-assets.md)

## Implementation Steps
1. Camera model
2. Transitions
3. Reduced-motion setting

## Expected Files / Modules
frontend/src/courtroom/camera/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Reduced motion disables shake

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
