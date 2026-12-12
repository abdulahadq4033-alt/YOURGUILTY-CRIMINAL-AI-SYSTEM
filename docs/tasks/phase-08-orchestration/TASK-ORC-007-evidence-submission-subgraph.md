# TASK-ORC-007: Evidence submission subgraph

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Submit → judge review → executor → disclosure.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-005](../phase-08-orchestration/TASK-ORC-005-langgraph-parent-graph-and-trialstate.md), [TASK-ORC-004](../phase-08-orchestration/TASK-ORC-004-evidence-workflow-state-machine.md)

## Implementation Steps
1. Implement subgraph
2. Opposing objection hook
3. Emit events

## Expected Files / Modules
backend/yourguilty/orchestration/graphs/submission.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Judge cannot admit without a valid submission

## Testing Requirements
Scripted-agent tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
