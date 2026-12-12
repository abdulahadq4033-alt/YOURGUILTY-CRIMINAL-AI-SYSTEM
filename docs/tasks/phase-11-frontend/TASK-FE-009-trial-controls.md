# TASK-FE-009: Trial controls

Status: NOT_STARTED
Priority: MEDIUM
Phase: 11
Scope: MVP
Estimated Complexity: SMALL

## Objective
Start/pause/resume/step/cancel UI.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-FE-006](../phase-11-frontend/TASK-FE-006-websocket-client-with-resume-and-event-store.md)

## Implementation Steps
1. Controls bound to API
2. Disabled states
3. Confirmation for cancel

## Expected Files / Modules
frontend/src/features/controls/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Controls reflect server state

## Testing Requirements
E2E. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
