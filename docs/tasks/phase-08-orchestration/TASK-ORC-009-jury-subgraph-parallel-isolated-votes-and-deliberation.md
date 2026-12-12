# TASK-ORC-009: Jury subgraph (parallel isolated votes and deliberation)

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: LARGE

## Objective
Fan-out independent votes, sealed until all committed, deliberation rounds, final votes.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-005](../phase-08-orchestration/TASK-ORC-005-langgraph-parent-graph-and-trialstate.md)

## Implementation Steps
1. Parallel nodes with isolated contexts
2. Sealed vote store and reveal event
3. Deterministic aggregation with tie rule

## Expected Files / Modules
backend/yourguilty/orchestration/graphs/jury.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Initial votes unreadable by other jurors until reveal

## Testing Requirements
Independence tests with forged votes. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
