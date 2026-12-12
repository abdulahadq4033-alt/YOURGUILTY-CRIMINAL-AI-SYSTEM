# TASK-FE-006: WebSocket client with resume and event store

Status: NOT_STARTED
Priority: HIGH
Phase: 11
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Client-side event store.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-TRL-004](../phase-10-trial-integration/TASK-TRL-004-spectator-websocket-and-event-backfill.md), [TASK-FE-001](../phase-11-frontend/TASK-FE-001-frontend-shell-routing-and-generated-api-client.md)

## Implementation Steps
1. WS client with after_seq
2. Reducers by seq; gap backfill
3. Dedup

## Expected Files / Modules
frontend/src/ws/, store/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Reconnect yields consistent state

## Testing Requirements
Unit tests with simulated drops. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
