# TASK-AGT-008: Suspect agent and privileged channel

Status: NOT_STARTED
Priority: HIGH
Phase: 9
Scope: MVP
Estimated Complexity: LARGE

## Objective
Suspect knowledge model, interview/trial behavior, attorney-client channel.

## Technical Context
Specialist agents (agents/*.md). Related documents: agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md.

## Dependencies
[TASK-AGT-005](../phase-09-specialist-agents/TASK-AGT-005-witness-agent-and-knowledge-sheet-loading.md), [TASK-AGT-007](../phase-09-specialist-agents/TASK-AGT-007-knowledge-boundary-checker.md)

## Implementation Steps
1. Suspect sheet loader
2. Profile behavior parameters
3. Channel scoping {suspect, defense}

## Expected Files / Modules
backend/yourguilty/agents/suspect/
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Prosecutor/Judge retrieval never returns privileged channel content

## Testing Requirements
Channel leak tests. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Retrieval policy per role; deception is a case attribute; no direct agent-to-agent calls.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
