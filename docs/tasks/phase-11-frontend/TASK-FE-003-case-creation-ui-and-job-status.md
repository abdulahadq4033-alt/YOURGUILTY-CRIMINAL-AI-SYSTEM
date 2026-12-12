# TASK-FE-003: Case creation UI and job status

Status: NOT_STARTED
Priority: MEDIUM
Phase: 11
Scope: MVP
Estimated Complexity: SMALL

## Objective
Create a case via Truth Engine parameters.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-FE-002](../phase-11-frontend/TASK-FE-002-dashboard-and-case-management.md)

## Implementation Steps
1. Form
2. Job status display
3. Error handling

## Expected Files / Modules
frontend/src/features/cases/create/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Seed/difficulty set; job progress visible

## Testing Requirements
Component tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
