# TASK-FND-003: FastAPI application skeleton

Status: NOT_STARTED
Priority: HIGH
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
Minimal app with health endpoint, error format (RFC 7807), versioned router.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-001](../phase-01-foundation/TASK-FND-001-repository-layout-tooling-and-module-boundaries.md), [TASK-FND-002](../phase-01-foundation/TASK-FND-002-configuration-and-secrets-management.md)

## Implementation Steps
1. Create app factory and /health
2. Add exception handlers producing problem+json
3. Uniform 404 for missing and unauthorized

## Expected Files / Modules
backend/yourguilty/api/app.py, errors.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] GET /health returns 200
- [ ] Errors follow problem+json
- [ ] Unauthorized and missing share one response shape

## Testing Requirements
API tests with TestClient. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
