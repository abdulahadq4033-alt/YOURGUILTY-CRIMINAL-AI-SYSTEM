# TASK-TRL-001: End-to-end trial runner on the golden case

Status: NOT_STARTED
Priority: HIGH
Phase: 10
Scope: MVP
Estimated Complexity: LARGE

## Objective
Wire orchestrator, agents, governance and retrieval into a complete trial. Gate G4.

## Technical Context
Trial integration (orchestration/TRIAL_LIFECYCLE.md, api/*.md). Related documents: orchestration/TRIAL_LIFECYCLE.md, api/*.md.

## Dependencies
[TASK-AGT-001](../phase-09-specialist-agents/TASK-AGT-001-judge-agent.md), [TASK-AGT-002](../phase-09-specialist-agents/TASK-AGT-002-prosecutor-agent-and-private-workspace.md), [TASK-AGT-003](../phase-09-specialist-agents/TASK-AGT-003-defense-agent-workspace-and-existence-hiding.md), [TASK-AGT-004](../phase-09-specialist-agents/TASK-AGT-004-detective-agent-and-investigation-workflow.md), [TASK-AGT-005](../phase-09-specialist-agents/TASK-AGT-005-witness-agent-and-knowledge-sheet-loading.md), [TASK-AGT-007](../phase-09-specialist-agents/TASK-AGT-007-knowledge-boundary-checker.md), [TASK-AGT-008](../phase-09-specialist-agents/TASK-AGT-008-suspect-agent-and-privileged-channel.md), [TASK-AGT-009](../phase-09-specialist-agents/TASK-AGT-009-jury-agents-a-b-c.md)

## Implementation Steps
1. Runner service
2. Run with one real provider profile
3. Collect events and metrics

## Expected Files / Modules
backend/yourguilty/trial_runner.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Trial completes with zero canary leaks and zero accepted invalid actions

## Testing Requirements
E2E test with cassettes + manual real-model run. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update orchestration/TRIAL_LIFECYCLE.md, api/*.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Clients cannot submit agent actions; benchmark mode has no fallback.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
