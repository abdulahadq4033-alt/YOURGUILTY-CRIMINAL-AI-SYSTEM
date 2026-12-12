# TASK-AGT-007: Knowledge Boundary Checker

Status: NOT_STARTED
Priority: HIGH
Phase: 9
Scope: MVP
Estimated Complexity: MEDIUM

## Objective
Compare testimony claims with knowledge sheet and honesty profile.

## Technical Context
Specialist agents (agents/*.md). Related documents: agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md.

## Dependencies
[TASK-AGT-006](../phase-09-specialist-agents/TASK-AGT-006-claim-extraction-service-court-reporter.md), [TASK-TRU-006](../phase-05-truth-engine/TASK-TRU-006-bundle-publisher-grants-knowledge-sheets-memory-seeds.md)

## Implementation Steps
1. Deterministic matching of ids/times/places
2. NLI/LLM advisory for the rest
3. Reject-and-retry then fallback to 'I don't recall'

## Expected Files / Modules
backend/yourguilty/agents/boundary.py
(Suggestions only; do not overwrite existing files — inspect first.)

## Interfaces and Contracts
See the documents above; shared types live in `backend/yourguilty/domain` (TASK-FND-007). Do not change an APPROVED decision; log issues in ARCHITECTURAL_DECISIONS.md "Open issues".

## Acceptance Criteria
- [ ] Out-of-sheet fact rejected; mistaken belief allowed; lie only on lie_targets

## Testing Requirements
Tests on seeded cases. All new code must keep the security invariants (governance/SECURITY_POLICIES.md) green.

## Documentation Updates
Update agents/<role>_AGENT.md, agents/SHARED_AGENT_HARNESS.md where behavior differs from the spec; update the status row in MASTER_TASK_TRACKER.md only after verification.

## Risks and Constraints
Retrieval policy per role; deception is a case attribute; no direct agent-to-agent calls.

## Completion Report
_Not completed. Fill in after implementation: what was implemented, files changed, tests run and results, deviations, open issues._
