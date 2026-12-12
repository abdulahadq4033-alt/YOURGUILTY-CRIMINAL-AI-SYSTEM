# TASK-FE-001: Frontend shell, routing and generated API client

Status: NOT_STARTED
Priority: HIGH
Phase: 11
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
React+TS+Vite+Tailwind app skeleton.

## Technical Context
Frontend (frontend/FRONTEND_ARCHITECTURE.md). Related documents: frontend/*.md, api/*.md.

## Dependencies
[TASK-TRL-003](../phase-10-trial-integration/TASK-TRL-003-trial-control-api.md)

## Implementation Steps
1. Scaffold app (do not replace existing working frontend code; integrate)
2. Generate client from OpenAPI
3. Routing and layout

## Expected Files / Modules
frontend/src/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] App builds and talks to API
- [ ] Existing code preserved

## Testing Requirements
Build + smoke tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update frontend/*.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not replace existing working frontend code; no provider keys in the client.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
