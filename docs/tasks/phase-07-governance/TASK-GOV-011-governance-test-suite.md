# TASK-GOV-011: Governance test suite

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Cover unauthorized actions, invalid refs, stale versions, direct-write attempts.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-009](../phase-07-governance/TASK-GOV-009-authorized-executor.md)

## Implementation Steps
1. Build matrix tests from docs
2. Attempt state mutation outside executor
3. Replay duplicates

## Expected Files / Modules
backend/tests/governance/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] All cases from TESTING_STRATEGY (governance rows) pass

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
