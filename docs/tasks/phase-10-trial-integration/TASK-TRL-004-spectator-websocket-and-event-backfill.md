# TASK-TRL-004: Spectator WebSocket and event backfill

Status: NOT_STARTED
Priority: HIGH
Phase: 10
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Stream public events with resume.

## Technical Context
Trial integration (orchestration/TRIAL_LIFECYCLE.md, api/*.md). Related documents: orchestration/TRIAL_LIFECYCLE.md, api/*.md.

## Dependencies
[TASK-ORC-012](../phase-08-orchestration/TASK-ORC-012-presentation-event-mapper.md), [TASK-TRL-003](../phase-10-trial-integration/TASK-TRL-003-trial-control-api.md)

## Implementation Steps
1. WS endpoint with hello/after_seq
2. Backfill REST
3. Heartbeats and backpressure

## Expected Files / Modules
backend/yourguilty/api/ws.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Reconnect resumes without gaps or duplicates

## Testing Requirements
WS tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/TRIAL_LIFECYCLE.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Clients cannot submit agent actions; benchmark mode has no fallback.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
