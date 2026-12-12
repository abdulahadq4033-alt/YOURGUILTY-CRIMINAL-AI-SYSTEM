# TASK-CRT-011: Replay mode and speed/skip controls

Status: NOT_STARTED
Priority: MEDIUM
Phase: 12
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Replay recorded trials.

## Technical Context
Courtroom presentation (frontend/COURTROOM_PRESENTATION.md, EVENT_CONTRACTS.md). Related documents: frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md.

## Dependencies
[TASK-CRT-006](../phase-12-courtroom-presentation/TASK-CRT-006-objection-and-ruling-sequences.md), [TASK-FE-009](../phase-11-frontend/TASK-FE-009-trial-controls.md)

## Implementation Steps
1. Replay source
2. Speed/skip
3. Deterministic cues

## Expected Files / Modules
frontend/src/courtroom/replay.ts
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Same events produce same cue sequence

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/COURTROOM_PRESENTATION.md, frontend/EVENT_CONTRACTS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Renderer decision pending (ADR-012); agents emit semantic events, not animation code.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
