# TASK-FND-004: Structured logging with redaction and correlation IDs

Status: NOT_STARTED
Priority: MEDIUM
Phase: 1
Scope: MVP
Estimated Complexity: SMALL

## Objective
JSON logs with request/trial/principal correlation and a redaction filter.

## Technical Context
Foundation of the modular monolith (MASTER_ARCHITECTURE.md §1, TOOLING_CONFIGURATION.md). Related documents: TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md.

## Dependencies
[TASK-FND-003](../phase-01-foundation/TASK-FND-003-fastapi-application-skeleton.md)

## Implementation Steps
1. Implement logger setup
2. Add redaction filter for keys/tokens/private fields
3. Add middleware for correlation IDs

## Expected Files / Modules
backend/yourguilty/core/logging.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Secrets never printed
- [ ] Correlation ID present in all request logs

## Testing Requirements
Tests assert redaction of sample secrets. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update TOOLING_CONFIGURATION.md, MASTER_ARCHITECTURE.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Do not add business logic; keep domain package free of I/O.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
