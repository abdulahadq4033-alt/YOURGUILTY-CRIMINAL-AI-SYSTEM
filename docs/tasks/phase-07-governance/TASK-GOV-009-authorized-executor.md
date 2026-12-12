# TASK-GOV-009: Authorized Executor

Status: NOT_STARTED
Priority: HIGH
Phase: 7
Scope: MVP
Estimated Complexity: LARGE

## Objective
Only writer of trial events/state; transactional and idempotent.

## Technical Context
Governance and validation (governance/*.md). Related documents: governance/*.md.

## Dependencies
[TASK-GOV-008](../phase-07-governance/TASK-GOV-008-validationorchestrator-and-rejection-contract.md), [TASK-DB-005](../phase-02-database/TASK-DB-005-trial-tables-with-append-only-event-log.md)

## Implementation Steps
1. Version check; append events; update projections
2. Idempotency by key
3. Grant revocation of other writers via DB permissions

## Expected Files / Modules
backend/yourguilty/governance/executor.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Concurrent duplicate submissions apply once
- [ ] No other module can write trial_events

## Testing Requirements
Concurrency tests (INV-04). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update governance/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Agents never mutate state; blocking stages are deterministic; uniform rejection messages.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
