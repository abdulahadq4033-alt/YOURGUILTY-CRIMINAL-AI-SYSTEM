# TASK-ORC-011: Scripted fake agents and orchestration test suite

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Complete a full trial with scripted agents and verify replay equality.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-006](../phase-08-orchestration/TASK-ORC-006-examination-and-objection-review-subgraphs.md), [TASK-ORC-007](../phase-08-orchestration/TASK-ORC-007-evidence-submission-subgraph.md), [TASK-ORC-008](../phase-08-orchestration/TASK-ORC-008-investigation-and-suspect-interview-subgraphs.md), [TASK-ORC-009](../phase-08-orchestration/TASK-ORC-009-jury-subgraph-parallel-isolated-votes-and-deliberation.md), [TASK-ORC-010](../phase-08-orchestration/TASK-ORC-010-checkpointer-recovery-timeouts-and-duplicate-protection.md)

## Implementation Steps
1. Scripted agent implementations
2. Full-trial test on golden case
3. Replay-from-log equality test

## Expected Files / Modules
backend/tests/orchestration/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Gate G3 satisfied

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
