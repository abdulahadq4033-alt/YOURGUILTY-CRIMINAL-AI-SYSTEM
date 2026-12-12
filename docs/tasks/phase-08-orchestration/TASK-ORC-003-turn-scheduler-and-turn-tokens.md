# TASK-ORC-003: Turn scheduler and turn tokens

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Issue/verify tokens with allowed_actions and deadlines.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-001](../phase-08-orchestration/TASK-ORC-001-trial-state-machine-and-phase-definitions.md), [TASK-GOV-004](../phase-07-governance/TASK-GOV-004-authorizationengine.md)

## Implementation Steps
1. Token model and signing
2. Compute allowed_actions from policy+state
3. Expiry handling

## Expected Files / Modules
backend/yourguilty/orchestration/turns.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Action without valid token rejected
- [ ] Allowed set matches state

## Testing Requirements
Tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
