# TASK-GOV-001: Action schemas and envelope

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Discriminated-union action models per VALIDATION_PIPELINE.md.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-FND-007](../phase-01-foundation/TASK-FND-007-domain-package-identifiers-enums-and-base-models.md)

## Implementation Steps
1. Implement action models
2. Envelope with turn token and expected_state_version
3. JSON schema generation per turn

## Expected Files / Modules
backend/yourguilty/governance/actions.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] All listed action types present
- [ ] Unknown fields forbidden

## Testing Requirements
Schema tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
