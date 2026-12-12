# TASK-FE-007: Transcript view with citations

Status: NOT_STARTED
Priority: MEDIUM
Phase: 11
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Record transcript UI.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-FE-006](../phase-11-frontend/TASK-FE-006-websocket-client-with-resume-and-event-store.md), [TASK-FE-004](../phase-11-frontend/TASK-FE-004-evidence-viewer.md)

## Implementation Steps
1. Transcript list
2. Clickable citations
3. Filters

## Expected Files / Modules
frontend/src/features/transcript/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Citations resolve

## Testing Requirements
E2E. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
