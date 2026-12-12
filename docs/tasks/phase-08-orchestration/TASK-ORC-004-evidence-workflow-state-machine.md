# TASK-ORC-004: Evidence workflow state machine

Status: NOT_STARTED
Priority: HIGH
Phase: 8
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
registered → private → submitted → under_review → admitted/excluded, with disclosure grants via executor.

## Technical Context
Orchestration (orchestration/*.md). Related documents: orchestration/*.md.

## Dependencies
[TASK-ORC-001](../phase-08-orchestration/TASK-ORC-001-trial-state-machine-and-phase-definitions.md), [TASK-DB-004](../phase-02-database/TASK-DB-004-access-control-tables-grants-disclosures-submissions-admissi.md)

## Implementation Steps
1. Define transitions
2. Hook to PermissionService updates
3. Index events trigger RAG pipeline

## Expected Files / Modules
backend/yourguilty/orchestration/evidence_workflow.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Admission grants record access; exclusion does not widen access

## Testing Requirements
Workflow tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
State contains IDs only; event log is source of truth; no LLM supervisor.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
