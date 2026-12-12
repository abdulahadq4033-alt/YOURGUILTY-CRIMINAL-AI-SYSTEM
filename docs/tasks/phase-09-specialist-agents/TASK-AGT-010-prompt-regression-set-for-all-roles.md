# TASK-AGT-010: Prompt regression set for all roles

Status: NOT_STARTED
Priority: MEDIUM
Phase: 9
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Promptfoo or equivalent regression with cassettes.

## Technical Context
Specialist agents (agents/*.md). Related documents: agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md.

## Dependencies
[TASK-AGT-001](../phase-09-specialist-agents/TASK-AGT-001-judge-agent.md), [TASK-AGT-002](../phase-09-specialist-agents/TASK-AGT-002-prosecutor-agent-and-private-workspace.md), [TASK-AGT-003](../phase-09-specialist-agents/TASK-AGT-003-defense-agent-workspace-and-existence-hiding.md), [TASK-AGT-004](../phase-09-specialist-agents/TASK-AGT-004-detective-agent-and-investigation-workflow.md), [TASK-AGT-005](../phase-09-specialist-agents/TASK-AGT-005-witness-agent-and-knowledge-sheet-loading.md), [TASK-AGT-008](../phase-09-specialist-agents/TASK-AGT-008-suspect-agent-and-privileged-channel.md), [TASK-AGT-009](../phase-09-specialist-agents/TASK-AGT-009-jury-agents-a-b-c.md)

## Implementation Steps
1. Define cases per role
2. Assertions on schema validity and grounding
3. CI-friendly cassette mode

## Expected Files / Modules
tests/prompts/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Suite runs offline from cassettes

## Testing Requirements
Suite itself. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Retrieval policy per role; deception is a case attribute; no direct agent-to-agent calls.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
