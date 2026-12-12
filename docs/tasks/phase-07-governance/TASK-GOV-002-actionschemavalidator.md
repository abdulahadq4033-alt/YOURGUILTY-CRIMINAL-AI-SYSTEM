# TASK-GOV-002: ActionSchemaValidator

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: SMALL

## Objective
Blocking schema/size validation.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-001](../phase-07-governance/TASK-GOV-001-action-schemas-and-envelope.md)

## Implementation Steps
1. Implement validator
2. Return Rejection codes
3. Fuzz tests

## Expected Files / Modules
backend/yourguilty/governance/schema_validator.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Invalid payloads rejected with SCHEMA

## Testing Requirements
Fuzz tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
