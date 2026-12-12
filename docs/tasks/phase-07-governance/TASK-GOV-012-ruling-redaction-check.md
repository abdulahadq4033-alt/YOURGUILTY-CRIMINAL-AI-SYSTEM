# TASK-GOV-012: Ruling redaction check

Status: NOT_STARTED
Priority: MEDIUM
Phase: 7
Scope: MVP
Estimated Complexity: SMALL

## Objective
Ensure public rulings do not quote judge-only content.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-009](../phase-07-governance/TASK-GOV-009-authorized-executor.md)

## Implementation Steps
1. Compare ruling text to judge-only sources
2. Block/redact on overlap above threshold
3. Log events

## Expected Files / Modules
backend/yourguilty/governance/redaction.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Planted quote in a ruling is blocked

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
