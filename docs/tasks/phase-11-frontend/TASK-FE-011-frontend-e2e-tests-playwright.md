# TASK-FE-011: Frontend E2E tests (Playwright)

Status: NOT_STARTED
Priority: MEDIUM
Phase: 11
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Automated flows with recorded events.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-FE-007](../phase-11-frontend/TASK-FE-007-transcript-view-with-citations.md), [TASK-FE-009](../phase-11-frontend/TASK-FE-009-trial-controls.md), [TASK-FE-010](../phase-11-frontend/TASK-FE-010-verdict-report-view.md)

## Implementation Steps
1. Playwright setup
2. Tests for create→watch→report
3. WS reconnect test

## Expected Files / Modules
frontend/e2e/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Flows pass in CI with replay backend

## Testing Requirements
Playwright suite. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
