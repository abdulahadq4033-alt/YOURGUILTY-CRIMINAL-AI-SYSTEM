# TASK-ORC-001: Trial state machine and phase definitions

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Implement phases and transitions from TRIAL_ORCHESTRATOR.md.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-GOV-009](../phase-07-governance/TASK-GOV-009-authorized-executor.md)

## Implementation Steps
1. Phase enum + transition table
2. Transition guards
3. Forced-advance rule for deadlock

## Expected Files / Modules
backend/yourguilty/orchestration/state_machine.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] No phase skipping possible
- [ ] Deadlock handling logged

## Testing Requirements
Transition tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
