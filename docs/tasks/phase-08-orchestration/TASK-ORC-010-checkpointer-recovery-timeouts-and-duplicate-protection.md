# TASK-ORC-010: Checkpointer, recovery, timeouts and duplicate protection

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: LARGE

## Objective
Resume after crash; log-ahead reconciliation.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-005](../phase-08-orchestration/TASK-ORC-005-langgraph-parent-graph-and-trialstate.md), [TASK-ORC-002](../phase-08-orchestration/TASK-ORC-002-event-log-service-and-spectator-event-schema.md)

## Implementation Steps
1. Configure checkpointer (package to be verified)
2. Reconcile state_version vs log head
3. Timeouts → pass; duplicate idempotency

## Expected Files / Modules
backend/yourguilty/orchestration/recovery.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Kill-and-resume yields identical event log
- [ ] Checkpoint tables contain no canaries

## Testing Requirements
Recovery tests (gate G3). All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
