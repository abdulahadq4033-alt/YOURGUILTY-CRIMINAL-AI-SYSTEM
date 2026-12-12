# TASK-FE-002: Dashboard and case management

Status: NOT_STARTED
Priority: MEDIUM
Phase: 11
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
List cases/trials and show case detail.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-FE-001](../phase-11-frontend/TASK-FE-001-frontend-shell-routing-and-generated-api-client.md)

## Implementation Steps
1. Dashboard views
2. Case detail with public profiles
3. Status polling

## Expected Files / Modules
frontend/src/features/cases/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No truth data in any response

## Testing Requirements
Component tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
