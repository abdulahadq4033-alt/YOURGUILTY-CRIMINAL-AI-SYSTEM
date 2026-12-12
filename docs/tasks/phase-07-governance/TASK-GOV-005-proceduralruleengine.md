# TASK-GOV-005: ProceduralRuleEngine

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: LARGE

## Objective
Rule checks for objection windows, examination order, evidence workflow, disclosure.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-003](../phase-07-governance/TASK-GOV-003-agentpolicyregistry-and-role-phase-action-matrix.md), [TASK-DB-005](../phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md)

## Implementation Steps
1. Implement rules as pure functions over state
2. Rule table with codes
3. Unit tests per rule

## Expected Files / Modules
backend/yourguilty/governance/rules.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Rule set documented; each rule has tests

## Testing Requirements
Rule tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
