# TASK-CRT-009: Audio manager

Status: NOT_STARTED
Priority: MEDIUM
Phase: 12
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Music/SFX with mute, volume, autoplay policy.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-002](../phase-12-courtroom-presentation/TASK-CRT-002-courtroomrenderer-interface-and-presentationplanner.md)

## Implementation Steps
1. Audio manager (library per decision)
2. Event-to-sfx mapping
3. User controls

## Expected Files / Modules
frontend/src/courtroom/audio/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No audio before user gesture; mute persists

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
