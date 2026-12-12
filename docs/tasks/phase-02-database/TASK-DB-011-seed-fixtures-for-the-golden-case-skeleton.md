# TASK-DB-011: Seed fixtures for the golden-case skeleton

Status: NOT_STARTED
Priority: MEDIUM
Phase: 2
Scope: MVP
Estimated Complexity: SMALL

## Objective
Fixture loader to create case rows, principals, empty evidence for tests.

## Technical Context
Data model and permission core (DATA_MODEL.md, governance/AGENT_PERMISSIONS.md, SECURITY_POLICIES.md). Related documents: DATA_MODEL.md, governance/AGENT_PERMISSIONS.md.

## Dependencies
[TASK-DB-005](../phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md), [TASK-DB-006](../phase-02-database/TASK-DB-006-claims-and-timeline-tables.md)

## Implementation Steps
1. Write loaders
2. Provide factory functions for tests
3. Document usage

## Expected Files / Modules
backend/tests/support/fixtures.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] One call yields a case with principals and grants

## Testing Requirements
Used by later tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update DATA_MODEL.md, governance/AGENT_PERMISSIONS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Authoritative ACL lives in grants; never rely on metadata filters alone. Hidden truth in a separate schema/role.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
