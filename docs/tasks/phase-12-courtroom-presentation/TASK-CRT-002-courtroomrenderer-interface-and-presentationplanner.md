# TASK-CRT-002: CourtroomRenderer interface and PresentationPlanner

Status: NOT_STARTED
Priority: HIGH
Phase: 12
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Interface independent of engine; map events to cues.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-001](../phase-12-courtroom-presentation/TASK-CRT-001-courtroom-renderer-decision-spike-adr-012.md), [TASK-FE-006](../phase-11-frontend/TASK-FE-006-websocket-client-with-resume-and-event-store.md)

## Implementation Steps
1. Define Cue types and renderer interface
2. Planner from events
3. Duration/speed handling

## Expected Files / Modules
frontend/src/courtroom/planner.ts
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Planner unit tests for every event type

## Testing Requirements
Unit tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
