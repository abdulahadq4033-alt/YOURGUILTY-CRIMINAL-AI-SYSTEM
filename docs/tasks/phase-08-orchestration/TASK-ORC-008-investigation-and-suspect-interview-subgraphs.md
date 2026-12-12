# TASK-ORC-008: Investigation and suspect-interview subgraphs

Status: NOT_STARTED
Priority: MEDIUM
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Bounded Detective workflow and interview loop.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-005](../phase-08-orchestration/TASK-ORC-005-langgraph-parent-graph-and-trialstate.md)

## Implementation Steps
1. Implement plan/retrieve/inspect/decide/report flow
2. Interview loop with round cap
3. Persist reports with labels

## Expected Files / Modules
backend/yourguilty/orchestration/graphs/investigation.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Budgets enforced
- [ ] Reports labeled by inputs

## Testing Requirements
Scripted tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
