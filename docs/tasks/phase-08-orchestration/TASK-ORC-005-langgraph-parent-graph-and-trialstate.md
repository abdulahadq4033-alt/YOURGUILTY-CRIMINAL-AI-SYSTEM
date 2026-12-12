# TASK-ORC-005: LangGraph parent graph and TrialState

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Parent graph with IDs-only state.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-003](../phase-08-orchestration/TASK-ORC-003-turn-scheduler-and-turn-tokens.md)

## Implementation Steps
1. Define TrialState
2. Build phase nodes and conditional edges
3. Assert no private text in state via schema

## Expected Files / Modules
backend/yourguilty/orchestration/graphs/trial.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Graph compiles; state schema has no free-text private fields

## Testing Requirements
Canary scan of state. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
