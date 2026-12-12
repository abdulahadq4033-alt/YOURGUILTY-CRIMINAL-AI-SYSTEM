# TASK-FE-004: Evidence viewer

Status: NOT_STARTED
Priority: HIGH
Phase: 11
Scope: MVP
Estimated Complexity: LARGE

## Objective
View PDFs/images with locator jump and derived-observation markers.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-FE-002](../phase-11-frontend/TASK-FE-002-dashboard-and-case-management.md)

## Implementation Steps
1. PDF/image viewer
2. Locator navigation
3. Derived vs original labeling

## Expected Files / Modules
frontend/src/features/evidence/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Citation click opens the right page/region

## Testing Requirements
E2E with golden evidence. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
